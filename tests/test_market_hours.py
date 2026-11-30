"""A 股连续竞价时段测试。

@author jiaolin
"""

from __future__ import annotations

from datetime import datetime

from app.market_hours import SHANGHAI_TZ, is_a_share_continuous_trading, next_refresh_at


def _dt(year: int, month: int, day: int, hour: int, minute: int) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=SHANGHAI_TZ)


def test_open_in_morning_session() -> None:
    # 2026-11-30 是周一
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 9, 30)) is True
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 10, 15)) is True


def test_open_in_afternoon_session() -> None:
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 13, 0)) is True
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 14, 59)) is True


def test_closed_at_lunch() -> None:
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 11, 30)) is False
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 12, 0)) is False


def test_closed_before_0930() -> None:
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 9, 29)) is False


def test_closed_after_1500() -> None:
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 15, 0)) is False
    assert is_a_share_continuous_trading(_dt(2026, 11, 30, 20, 0)) is False


def test_closed_on_weekend() -> None:
    # 2026-11-28 周六，2026-11-29 周日
    assert is_a_share_continuous_trading(_dt(2026, 11, 28, 10, 0)) is False
    assert is_a_share_continuous_trading(_dt(2026, 11, 29, 14, 0)) is False


def test_next_refresh_during_session() -> None:
    now = _dt(2026, 11, 30, 10, 0)
    updated = _dt(2026, 11, 30, 10, 0)
    assert next_refresh_at(now, updated) == _dt(2026, 11, 30, 10, 5)


def test_next_refresh_at_lunch_points_to_afternoon() -> None:
    now = _dt(2026, 11, 30, 12, 0)
    assert next_refresh_at(now, None) == _dt(2026, 11, 30, 13, 0)
