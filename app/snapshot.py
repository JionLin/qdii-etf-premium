"""QDII ETF 溢价快照缓存与刷新策略。

@author jiaolin
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from app.eastmoney import fetch_qdii_etf_quotes
from app.market_hours import (
    REFRESH_INTERVAL,
    SHANGHAI_TZ,
    is_a_share_continuous_trading,
    next_refresh_at,
)
from app.notify import NotifyService

logger = logging.getLogger(__name__)


FetchFunc = Callable[[], list[dict[str, Any]]]


@dataclass
class SnapshotState:
    """内存中的最新快照状态。"""

    market_open: bool = False
    updated_at: datetime | None = None
    next_refresh_at: datetime | None = None
    items: list[dict[str, Any]] = field(default_factory=list)
    stale: bool = False
    last_error: str | None = None


class SnapshotService:
    """按交易时段控制刷新的快照服务。"""

    def __init__(
        self,
        fetch_func: FetchFunc | None = None,
        notify_service: NotifyService | None = None,
    ) -> None:
        self._fetch_func = fetch_func or fetch_qdii_etf_quotes
        self._notify_service = notify_service
        self._lock = threading.Lock()
        self._state = SnapshotState()

    def get_snapshot(self, now: datetime | None = None) -> dict[str, Any]:
        """返回当前快照；必要时触发上游刷新。

        @param now: 可选当前时间（测试注入）
        @return: API 响应字典
        """
        current = now.astimezone(SHANGHAI_TZ) if now and now.tzinfo else (
            now.replace(tzinfo=SHANGHAI_TZ) if now else datetime.now(SHANGHAI_TZ)
        )
        with self._lock:
            should_refresh = self._should_refresh(current)
            if should_refresh:
                self._refresh_locked(current)
            else:
                self._state.market_open = is_a_share_continuous_trading(current)
                self._state.next_refresh_at = next_refresh_at(
                    current, self._state.updated_at
                )
            return self._to_payload(self._state)

    def _should_refresh(self, current: datetime) -> bool:
        if not self._state.items:
            return True
        if not is_a_share_continuous_trading(current):
            return False
        if self._state.updated_at is None:
            return True
        elapsed = current - self._state.updated_at
        return elapsed >= REFRESH_INTERVAL

    def _refresh_locked(self, current: datetime) -> None:
        market_open = is_a_share_continuous_trading(current)
        refreshed_ok = False
        try:
            items = self._fetch_func()
            if not items:
                raise RuntimeError("upstream returned empty QDII ETF list")
            self._state.items = items
            self._state.updated_at = current
            self._state.stale = False
            self._state.last_error = None
            refreshed_ok = True
            logger.info("snapshot refreshed with %s items", len(items))
        except Exception as exc:  # noqa: BLE001 - 保留旧快照
            self._state.stale = bool(self._state.items)
            self._state.last_error = str(exc)
            if not self._state.items:
                self._state.updated_at = None
            logger.warning("snapshot refresh failed: %s", exc)
        self._state.market_open = market_open
        self._state.next_refresh_at = next_refresh_at(current, self._state.updated_at)
        if refreshed_ok and self._notify_service is not None:
            try:
                self._notify_service.maybe_notify(self._state.items, now=current)
            except Exception as exc:  # noqa: BLE001 - 通知不得影响行情接口
                logger.warning("notify hook failed: %s", exc)

    @staticmethod
    def _to_payload(state: SnapshotState) -> dict[str, Any]:
        return {
            "market_open": state.market_open,
            "updated_at": state.updated_at.isoformat() if state.updated_at else None,
            "next_refresh_at": (
                state.next_refresh_at.isoformat() if state.next_refresh_at else None
            ),
            "stale": state.stale,
            "last_error": state.last_error,
            "items": state.items,
        }
