"""页面与 API 字段对齐的静态检查。

@author jiaolin
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_page_references_expected_api_fields() -> None:
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

    assert 'id="marketStatus"' in html
    assert 'id="updatedAt"' in html
    assert 'id="nextRefreshAt"' in html
    assert 'id="staleRow"' in html

    for key in (
        "code",
        "name",
        "price",
        "change_percent",
        "iopv",
        "premium_percent",
        "turnover",
        "quote_time",
    ):
        assert f'data-key="{key}"' in html
        assert f"item.{key}" in js or key in js

    assert "/api/qdii-etf/premiums" in js
    assert "payload.market_open" in js
    assert "payload.updated_at" in js
    assert "payload.next_refresh_at" in js
    assert "payload.stale" in js
    assert "premium_percent" in js
