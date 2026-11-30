"""快照服务与溢价字段一致性测试。

@author jiaolin
"""

from __future__ import annotations

from datetime import datetime

import pytest

from app.market_hours import SHANGHAI_TZ
from app.premium import compute_premium_percent
from app.snapshot import SnapshotService


def test_premium_percent_computed_from_price_and_iopv() -> None:
    price = 1.102
    iopv = 1.08

    def fake_fetch():
        return [
            {
                "code": "513100",
                "name": "纳指ETF国泰",
                "price": price,
                "change_percent": 1.2,
                "iopv": iopv,
                "premium_percent": round(compute_premium_percent(price, iopv), 4),
                "turnover": 1_000_000.0,
                "quote_time": "2026-11-30 10:00:00",
            }
        ]

    service = SnapshotService(fetch_func=fake_fetch)
    payload = service.get_snapshot(datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ))
    item = payload["items"][0]
    expected = (price - iopv) / iopv * 100
    assert item["premium_percent"] == pytest.approx(expected, abs=1e-4)
    assert payload["market_open"] is True
    assert payload["stale"] is False


def test_keeps_previous_snapshot_when_fetch_fails() -> None:
    calls = {"n": 0}

    def flaky_fetch():
        calls["n"] += 1
        if calls["n"] == 1:
            return [
                {
                    "code": "159920",
                    "name": "恒生ETF华夏",
                    "price": 1.5,
                    "change_percent": 0.1,
                    "iopv": 1.48,
                    "premium_percent": round(compute_premium_percent(1.5, 1.48), 4),
                    "turnover": 100.0,
                    "quote_time": "2026-11-30 10:00:00",
                }
            ]
        raise RuntimeError("upstream down")

    service = SnapshotService(fetch_func=flaky_fetch)
    first = service.get_snapshot(datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ))
    assert len(first["items"]) == 1

    second = service.get_snapshot(datetime(2026, 11, 30, 10, 6, tzinfo=SHANGHAI_TZ))
    assert second["stale"] is True
    assert second["items"][0]["code"] == "159920"
    assert second["last_error"]


def test_no_refresh_outside_market_hours_when_snapshot_exists() -> None:
    calls = {"n": 0}

    def counting_fetch():
        calls["n"] += 1
        return [
            {
                "code": "513100",
                "name": "纳指ETF国泰",
                "price": 1.0,
                "change_percent": 0.0,
                "iopv": 1.0,
                "premium_percent": 0.0,
                "turnover": 1.0,
                "quote_time": "2026-11-30 15:00:00",
            }
        ]

    service = SnapshotService(fetch_func=counting_fetch)
    # 首次无缓存，即使收盘也允许拉一次
    service.get_snapshot(datetime(2026, 11, 30, 16, 0, tzinfo=SHANGHAI_TZ))
    assert calls["n"] == 1
    # 盘后再请求不应继续打上游
    service.get_snapshot(datetime(2026, 11, 30, 16, 10, tzinfo=SHANGHAI_TZ))
    assert calls["n"] == 1


def test_qdii_type_helper_not_naive_prefix() -> None:
    from app.eastmoney import is_qdii_fund_type

    assert is_qdii_fund_type("指数型-海外股票", "纳指ETF国泰") is True
    assert is_qdii_fund_type("QDII-普通股票", "某某QDII") is True
    assert is_qdii_fund_type("股票型", "沪深300ETF") is False
