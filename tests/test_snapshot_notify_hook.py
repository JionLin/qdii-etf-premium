"""快照刷新挂钩通知（mock，不打真实飞书）。

@author jiaolin
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from app.market_hours import SHANGHAI_TZ
from app.notify import NotifyService
from app.snapshot import SnapshotService


def test_snapshot_refresh_triggers_notify_during_market_hours(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[str] = []

    def fake_send(webhook_url: str, text: str) -> None:
        sent.append(text)

    monkeypatch.setenv("FEISHU_WEBHOOK_URL", "https://example.com/hook")
    notify = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
        send_func=fake_send,
    )

    def fake_fetch():
        return [
            {
                "code": "513100",
                "name": "纳指ETF国泰",
                "price": 1.0,
                "change_percent": 0.0,
                "iopv": 1.02,
                "premium_percent": -1.9608,
                "turnover": 1.0,
                "quote_time": "2026-11-30 10:00:00",
            }
        ]

    service = SnapshotService(fetch_func=fake_fetch, notify_service=notify)
    payload = service.get_snapshot(datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ))
    assert payload["items"]
    assert len(sent) == 1
    assert "513100" in sent[0]
