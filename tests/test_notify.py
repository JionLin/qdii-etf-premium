"""飞书通知：阈值、自选、去重、盘后跳过（全部 mock HTTP）。

@author jiaolin
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from app.market_hours import SHANGHAI_TZ
from app.notify import (
    PREMIUM_NOTIFY_THRESHOLD,
    NotifyService,
    qualifies_for_notify,
    select_new_qualifying_items,
)


def _item(code: str, premium: float, name: str = "测试ETF") -> dict:
    return {
        "code": code,
        "name": name,
        "price": 1.0,
        "iopv": 1.0,
        "premium_percent": premium,
        "change_percent": 0.0,
        "turnover": 1.0,
        "quote_time": "2026-11-30 10:00:00",
    }


def test_threshold_includes_exactly_3_and_discounts_excludes_above() -> None:
    assert qualifies_for_notify(3.0) is True
    assert qualifies_for_notify(2.99) is True
    assert qualifies_for_notify(0.0) is True
    assert qualifies_for_notify(-1.5) is True
    assert qualifies_for_notify(3.01) is False
    assert qualifies_for_notify(4.0) is False
    assert PREMIUM_NOTIFY_THRESHOLD == 3.0


def test_watchlist_filters_eligibility() -> None:
    items = [
        _item("513100", 1.0, "纳指"),
        _item("159920", -0.5, "恒生"),
        _item("513500", 2.0, "标普"),
    ]
    selected = select_new_qualifying_items(
        items,
        watchlist=["513100", "513500"],
        already_notified=set(),
    )
    codes = [x["code"] for x in selected]
    assert codes == ["513100", "513500"]
    assert "159920" not in codes


def test_empty_watchlist_means_all_qualifying() -> None:
    items = [
        _item("513100", 1.0),
        _item("159920", 3.5),
        _item("513050", -0.2),
    ]
    selected = select_new_qualifying_items(
        items,
        watchlist=[],
        already_notified=set(),
    )
    assert [x["code"] for x in selected] == ["513100", "513050"]


def test_no_watchlist_sends_one_digest_not_per_item(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []

    def fake_send(webhook_url: str, text: str) -> None:
        sent.append(text)

    monkeypatch.setenv("FEISHU_WEBHOOK_URL", "https://example.com/hook")
    service = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
        send_func=fake_send,
    )
    service.save_watchlist([])
    now = datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ)
    items = [_item("513100", 1.0, "纳指"), _item("159920", -1.0, "恒生")]
    result = service.maybe_notify(items, now=now)
    assert result["sent"] is True
    assert len(sent) == 1
    assert "513100" in sent[0]
    assert "159920" in sent[0]


def test_same_code_not_sent_twice_same_trading_day(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []

    def fake_send(webhook_url: str, text: str) -> None:
        sent.append(text)

    monkeypatch.setenv("FEISHU_WEBHOOK_URL", "https://example.com/hook")
    service = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
        send_func=fake_send,
    )
    now = datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ)
    items = [_item("513100", 1.0, "纳指")]
    assert service.maybe_notify(items, now=now)["sent"] is True
    assert len(sent) == 1

    later = datetime(2026, 11, 30, 14, 0, tzinfo=SHANGHAI_TZ)
    assert service.maybe_notify(items, now=later)["sent"] is False
    assert len(sent) == 1


def test_followup_digest_only_new_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []

    def fake_send(webhook_url: str, text: str) -> None:
        sent.append(text)

    monkeypatch.setenv("FEISHU_WEBHOOK_URL", "https://example.com/hook")
    service = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
        send_func=fake_send,
    )
    morning = datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ)
    service.maybe_notify([_item("513100", 1.0, "纳指")], now=morning)
    afternoon = datetime(2026, 11, 30, 14, 0, tzinfo=SHANGHAI_TZ)
    service.maybe_notify(
        [_item("513100", 1.0, "纳指"), _item("159920", -0.5, "恒生")],
        now=afternoon,
    )
    assert len(sent) == 2
    assert "513100" in sent[0]
    assert "159920" in sent[1]
    assert "513100" not in sent[1]


def test_no_send_when_market_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []

    def fake_send(webhook_url: str, text: str) -> None:
        sent.append(text)

    monkeypatch.setenv("FEISHU_WEBHOOK_URL", "https://example.com/hook")
    service = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
        send_func=fake_send,
    )
    closed = datetime(2026, 11, 30, 16, 0, tzinfo=SHANGHAI_TZ)
    result = service.maybe_notify([_item("513100", 1.0)], now=closed)
    assert result["sent"] is False
    assert sent == []


def test_missing_webhook_does_not_raise(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FEISHU_WEBHOOK_URL", raising=False)
    service = NotifyService(
        state_path=tmp_path / "notify_state.json",
        watchlist_path=tmp_path / "watchlist.json",
    )
    now = datetime(2026, 11, 30, 10, 0, tzinfo=SHANGHAI_TZ)
    result = service.maybe_notify([_item("513100", 1.0)], now=now)
    assert result["sent"] is False
    assert result["skipped_reason"] == "missing_webhook"


def test_env_example_exists_without_real_secret() -> None:
    root = Path(__file__).resolve().parents[1]
    example = root / ".env.example"
    assert example.exists()
    text = example.read_text(encoding="utf-8")
    assert "FEISHU_WEBHOOK_URL=" in text
    assert "hooks.feishu.cn" not in text or "your-webhook" in text.lower() or "placeholder" in text.lower() or "xxxx" in text.lower()
    # 不得提交真实 .env
    env_path = root / ".env"
    if env_path.exists():
        content = env_path.read_text(encoding="utf-8")
        assert "https://open.feishu.cn/open-apis/bot/v2/hook/" not in content or "xxxx" in content
