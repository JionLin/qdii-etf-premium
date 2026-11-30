"""东方财富 QDII ETF 行情拉取。

@author jiaolin
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from typing import Any

import httpx

from app.premium import compute_premium_percent

logger = logging.getLogger(__name__)

FUND_CODE_SEARCH_URL = "https://fund.eastmoney.com/js/fundcode_search.js"
ETF_CLIST_URLS = (
    "https://push2delay.eastmoney.com/api/qt/clist/get",
    "https://88.push2.eastmoney.com/api/qt/clist/get",
)

ETF_BOARD_FS = "b:MK0021,b:MK0022,b:MK0023,b:MK0024,b:MK0827"
CLIST_FIELDS = "f12,f14,f2,f3,f6,f124,f297,f441"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://quote.eastmoney.com/center/gridlist.html",
    "Accept": "application/json, text/plain, */*",
}

PAGE_SIZE = 100
PAGE_PAUSE_SECONDS = 0.45
MAX_RETRIES = 3


def is_qdii_fund_type(fund_type: str, fund_name: str = "") -> bool:
    """按基金类型/名称识别 QDII，而非仅靠代码前缀。

    @param fund_type: 天天基金基金类型
    @param fund_name: 基金简称
    @return: 是否属于 QDII 范畴
    """
    typ = fund_type or ""
    name = fund_name or ""
    if typ.startswith("QDII"):
        return True
    if "海外" in typ:
        return True
    if "QDII" in typ.upper() or "QDII" in name.upper():
        return True
    return False


def fetch_qdii_etf_quotes(client: httpx.Client | None = None) -> list[dict[str, Any]]:
    """拉取场内 QDII ETF 行情并自行计算溢价率。

    步骤：ETF 板块行情 ∩ 基金类型为 QDII/海外。

    @param client: 可选 httpx 客户端
    @return: 标准化行情列表
    """
    owns_client = client is None
    http = client or httpx.Client(headers=BROWSER_HEADERS, timeout=30.0, follow_redirects=True)
    try:
        qdii_codes = _load_qdii_code_set(http)
        etf_rows = _fetch_etf_clist(http)
        items: list[dict[str, Any]] = []
        for row in etf_rows:
            code = str(row.get("f12") or "").zfill(6)
            if code not in qdii_codes:
                continue
            name = str(row.get("f14") or qdii_codes[code][0])
            price = _to_float(row.get("f2"))
            iopv = _to_float(row.get("f441"))
            if price is None or iopv is None or iopv == 0:
                continue
            change_percent = _to_float(row.get("f3"))
            turnover = _to_float(row.get("f6"))
            quote_time = _format_quote_time(row.get("f124"), row.get("f297"))
            items.append(
                {
                    "code": code,
                    "name": name,
                    "price": price,
                    "change_percent": change_percent,
                    "iopv": iopv,
                    "premium_percent": round(compute_premium_percent(price, iopv), 4),
                    "turnover": turnover,
                    "quote_time": quote_time,
                }
            )
        items.sort(key=lambda x: x["premium_percent"], reverse=True)
        logger.info("fetched %s QDII ETF quotes", len(items))
        return items
    finally:
        if owns_client:
            http.close()


def _load_qdii_code_set(http: httpx.Client) -> dict[str, tuple[str, str]]:
    headers = {
        **BROWSER_HEADERS,
        "Referer": "https://fund.eastmoney.com/",
    }
    response = _get_with_retries(http, FUND_CODE_SEARCH_URL, headers=headers)
    text = response.text
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    payload = text.strip()
    if payload.startswith("var r = "):
        payload = payload[len("var r = ") :]
    if payload.endswith(";"):
        payload = payload[:-1]
    rows = json.loads(payload)
    result: dict[str, tuple[str, str]] = {}
    for row in rows:
        code = str(row[0]).zfill(6)
        name = str(row[2])
        fund_type = str(row[3])
        if is_qdii_fund_type(fund_type, name):
            result[code] = (name, fund_type)
    return result


def _fetch_etf_clist(http: httpx.Client) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    page = 1
    total = None
    while True:
        params = {
            "pn": str(page),
            "pz": str(PAGE_SIZE),
            "po": "1",
            "np": "1",
            "ut": "bd1d9ddb04089700cf9c27f6f7426281",
            "fltt": "2",
            "invt": "2",
            "fid": "f12",
            "fs": ETF_BOARD_FS,
            "fields": CLIST_FIELDS,
        }
        data = None
        last_error: Exception | None = None
        for url in ETF_CLIST_URLS:
            try:
                response = _get_with_retries(http, url, params=params)
                payload = response.json()
                data = payload.get("data") or {}
                break
            except Exception as exc:  # noqa: BLE001 - 上游多主机容错
                last_error = exc
                logger.debug("clist fetch failed via %s: %s", url, exc)
        if data is None:
            raise RuntimeError(f"failed to fetch ETF clist: {last_error}")

        diff = data.get("diff") or []
        if not diff:
            break
        rows.extend(diff)
        total = data.get("total") or len(rows)
        if page * PAGE_SIZE >= total:
            break
        page += 1
        time.sleep(PAGE_PAUSE_SECONDS)
    return rows


def _get_with_retries(
    http: httpx.Client,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = http.get(url, params=params, headers=headers)
            if response.status_code >= 500 or not response.content:
                raise httpx.HTTPStatusError(
                    f"upstream status {response.status_code}",
                    request=response.request,
                    response=response,
                )
            response.raise_for_status()
            return response
        except Exception as exc:  # noqa: BLE001 - 有限次重试
            last_error = exc
            sleep_for = 0.6 * attempt
            logger.debug("request retry %s for %s: %s", attempt, url, exc)
            time.sleep(sleep_for)
    raise RuntimeError(f"request failed after retries: {url}: {last_error}")


def _to_float(value: Any) -> float | None:
    if value is None or value == "-" or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_quote_time(ts: Any, date_int: Any) -> str | None:
    """将东方财富 f124（unix 秒）格式化为上海时间字符串。"""
    try:
        if ts is not None and ts != "-":
            seconds = int(ts)
            # 部分接口返回异常大整数，做简单归一
            if seconds > 10_000_000_000:
                seconds = seconds // 1000
            return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError, OverflowError):
        pass
    if date_int not in (None, "-"):
        text = str(date_int)
        if len(text) == 8:
            return f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
    return None
