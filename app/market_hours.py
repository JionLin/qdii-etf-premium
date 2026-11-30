"""A 股连续竞价时段判断（Asia/Shanghai）。

@author jiaolin
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")

MORNING_OPEN = time(9, 30)
MORNING_CLOSE = time(11, 30)
AFTERNOON_OPEN = time(13, 0)
AFTERNOON_CLOSE = time(15, 0)

REFRESH_INTERVAL = timedelta(minutes=5)


def is_a_share_continuous_trading(now: datetime | None = None) -> bool:
    """判断当前是否处于 A 股连续竞价时段。

    工作日 09:30–11:30 与 13:00–15:00（含起点、不含终点）。

    @param now: 带时区或 naive（naive 按上海时区解释）的时间；默认当前上海时间
    @return: True 表示连续竞价中
    """
    current = _as_shanghai(now)
    if current.weekday() >= 5:
        return False
    clock = current.time()
    in_morning = MORNING_OPEN <= clock < MORNING_CLOSE
    in_afternoon = AFTERNOON_OPEN <= clock < AFTERNOON_CLOSE
    return in_morning or in_afternoon


def next_refresh_at(now: datetime | None = None, last_updated: datetime | None = None) -> datetime:
    """计算下一次允许刷新的时间点。

    连续竞价内：相对 last_updated（或 now）加 5 分钟，且不晚于当前交易小节结束。
    非连续竞价：指向下一小节开盘。

    @param now: 当前时间
    @param last_updated: 最近一次成功快照时间
    @return: 上海时区的下一次刷新时间
    """
    current = _as_shanghai(now)
    if not is_a_share_continuous_trading(current):
        return _next_session_open(current)

    base = _as_shanghai(last_updated) if last_updated is not None else current
    candidate = base + REFRESH_INTERVAL
    session_end = _current_session_end(current)
    if candidate > session_end:
        return _next_session_open(session_end)
    if candidate < current:
        return current
    return candidate


def _as_shanghai(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(SHANGHAI_TZ)
    if value.tzinfo is None:
        return value.replace(tzinfo=SHANGHAI_TZ)
    return value.astimezone(SHANGHAI_TZ)


def _current_session_end(current: datetime) -> datetime:
    clock = current.time()
    if MORNING_OPEN <= clock < MORNING_CLOSE:
        return datetime.combine(current.date(), MORNING_CLOSE, tzinfo=SHANGHAI_TZ)
    return datetime.combine(current.date(), AFTERNOON_CLOSE, tzinfo=SHANGHAI_TZ)


def _next_session_open(current: datetime) -> datetime:
    current = _as_shanghai(current)
    clock = current.time()
    day = current.date()

    if current.weekday() < 5:
        if clock < MORNING_OPEN:
            return datetime.combine(day, MORNING_OPEN, tzinfo=SHANGHAI_TZ)
        if MORNING_CLOSE <= clock < AFTERNOON_OPEN:
            return datetime.combine(day, AFTERNOON_OPEN, tzinfo=SHANGHAI_TZ)
        if clock < AFTERNOON_CLOSE and AFTERNOON_OPEN <= clock:
            # still in afternoon session — caller should not hit this for closed path
            return datetime.combine(day, AFTERNOON_OPEN, tzinfo=SHANGHAI_TZ)

    next_day = day + timedelta(days=1)
    while next_day.weekday() >= 5:
        next_day += timedelta(days=1)
    return datetime.combine(next_day, MORNING_OPEN, tzinfo=SHANGHAI_TZ)
