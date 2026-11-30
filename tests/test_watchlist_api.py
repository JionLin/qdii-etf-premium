"""自选列表持久化与 API 行为。

@author jiaolin
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.watchlist import WatchlistStore


def test_watchlist_store_roundtrip(tmp_path: Path) -> None:
    store = WatchlistStore(tmp_path / "watchlist.json")
    assert store.load() == []
    store.save(["513100", "159920", "513100"])
    assert store.load() == ["513100", "159920"]


def test_watchlist_api_get_put(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import main as main_module

    path = tmp_path / "watchlist.json"
    monkeypatch.setattr(main_module, "watchlist_store", WatchlistStore(path))
    client = TestClient(app)
    assert client.get("/api/watchlist").json() == {"codes": []}
    resp = client.put("/api/watchlist", json={"codes": ["513100", "abc", "159920"]})
    assert resp.status_code == 200
    assert resp.json()["codes"] == ["513100", "159920"]
    assert client.get("/api/watchlist").json()["codes"] == ["513100", "159920"]
