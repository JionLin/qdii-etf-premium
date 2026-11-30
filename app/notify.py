"""QDII ETF 溢价达标飞书摘要通知。

@author jiaolin
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from app.feishu import send_feishu_text
from app.market_hours import SHANGHAI_TZ, is_a_share_continuous_trading
from app.watchlist import WatchlistStore

logger = logging.getLogger(__name__)

PREMIUM_NOTIFY_THRESHOLD = 3.0

SendFunc = Callable[[str, str], None]


def qualifies_for_notify(premium_percent: float | None) -> bool:
    """判断溢价率是否达到通知阈值（含折价与恰好 3.0）。

    @param premium_percent: 自行计算的溢价率百分比
    @return: True 表示应纳入候选
    """
    if premium_percent is None:
        return False
    try:
        value = float(premium_percent)
    except (TypeError, ValueError):
        return False
    return value <= PREMIUM_NOTIFY_THRESHOLD


def select_new_qualifying_items(
    items: list[dict[str, Any]],
    *,
    watchlist: list[str],
    already_notified: set[str],
) -> list[dict[str, Any]]:
    """筛选今日尚未通知的达标标的。

    自选非空时仅保留自选内代码；自选为空表示监控全部达标标的。

    @param items: 快照行情列表
    @param watchlist: 自选代码；空表示未配置
    @param already_notified: 当日已通知代码
    @return: 待纳入本轮摘要的条目
    """
    watch_set = {str(c).zfill(6) for c in watchlist} if watchlist else None
    selected: list[dict[str, Any]] = []
    for item in items:
        code = str(item.get("code") or "").zfill(6)
        if not code:
            continue
        if watch_set is not None and code not in watch_set:
            continue
        if code in already_notified:
            continue
        if not qualifies_for_notify(item.get("premium_percent")):
            continue
        selected.append(item)
    return selected


def format_digest_message(items: list[dict[str, Any]], now: datetime) -> str:
    """生成中文可读的飞书摘要正文。

    @param items: 待推送条目
    @param now: 推送时间（上海时区）
    @return: 文本消息
    """
    stamp = now.astimezone(SHANGHAI_TZ).strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "【QDII ETF 溢价提醒】",
        f"时间：{stamp}",
        f"条件：溢价率 ≤ {PREMIUM_NOTIFY_THRESHOLD:.1f}%（含折价）",
        f"本轮新增：{len(items)} 只",
        "",
    ]
    for item in items:
        premium = item.get("premium_percent")
        price = item.get("price")
        iopv = item.get("iopv")
        quote_time = item.get("quote_time") or stamp
        lines.append(
            f"{item.get('code')} {item.get('name')} | "
            f"溢价 {premium}% | 价 {price} | IOPV {iopv} | {quote_time}"
        )
    return "\n".join(lines)


class NotifyStateStore:
    """按交易日持久化已通知代码。"""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load_for_day(self, trading_day: date) -> set[str]:
        """读取指定交易日已通知代码。

        @param trading_day: Asia/Shanghai 日历日
        @return: 已通知代码集合
        """
        payload = self._read()
        if payload.get("trading_date") != trading_day.isoformat():
            return set()
        codes = payload.get("notified_codes") or []
        return {str(c).zfill(6) for c in codes}

    def mark_notified(self, trading_day: date, codes: list[str]) -> None:
        """合并写入当日已通知代码。

        @param trading_day: 交易日
        @param codes: 本轮新通知的代码
        """
        existing = self.load_for_day(trading_day)
        existing.update(str(c).zfill(6) for c in codes)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "trading_date": trading_day.isoformat(),
            "notified_codes": sorted(existing),
        }
        self._path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _read(self) -> dict[str, Any]:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}


class NotifyService:
    """在快照刷新后评估并发送飞书摘要。"""

    def __init__(
        self,
        *,
        state_path: Path,
        watchlist_path: Path,
        send_func: SendFunc | None = None,
        webhook_env: str = "FEISHU_WEBHOOK_URL",
    ) -> None:
        self._state_store = NotifyStateStore(state_path)
        self._watchlist_store = WatchlistStore(watchlist_path)
        self._send_func = send_func or send_feishu_text
        self._webhook_env = webhook_env

    def save_watchlist(self, codes: list[str]) -> list[str]:
        """保存自选（测试与 API 复用）。

        @param codes: 代码列表
        @return: 规范化结果
        """
        return self._watchlist_store.save(codes)

    def load_watchlist(self) -> list[str]:
        """读取自选。

        @return: 代码列表
        """
        return self._watchlist_store.load()

    def maybe_notify(
        self,
        items: list[dict[str, Any]],
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """按交易时段与去重规则尝试发送摘要。

        @param items: 最新快照条目
        @param now: 当前时间（可注入）
        @return: 发送结果摘要
        """
        current = _as_shanghai(now)
        if not is_a_share_continuous_trading(current):
            return {"sent": False, "skipped_reason": "market_closed", "codes": []}

        webhook = (os.getenv(self._webhook_env) or "").strip()
        if not webhook:
            return {"sent": False, "skipped_reason": "missing_webhook", "codes": []}

        trading_day = current.date()
        already = self._state_store.load_for_day(trading_day)
        watchlist = self._watchlist_store.load()
        selected = select_new_qualifying_items(
            items,
            watchlist=watchlist,
            already_notified=already,
        )
        if not selected:
            return {"sent": False, "skipped_reason": "nothing_new", "codes": []}

        text = format_digest_message(selected, current)
        try:
            self._send_func(webhook, text)
        except Exception as exc:  # noqa: BLE001 - 通知失败不得影响主流程
            logger.warning("feishu notify failed: %s", exc)
            return {
                "sent": False,
                "skipped_reason": "send_failed",
                "error": str(exc),
                "codes": [str(x.get("code")) for x in selected],
            }

        codes = [str(x.get("code")).zfill(6) for x in selected]
        self._state_store.mark_notified(trading_day, codes)
        logger.info("feishu digest sent for %s codes", len(codes))
        return {"sent": True, "skipped_reason": None, "codes": codes}


def _as_shanghai(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(SHANGHAI_TZ)
    if value.tzinfo is None:
        return value.replace(tzinfo=SHANGHAI_TZ)
    return value.astimezone(SHANGHAI_TZ)
