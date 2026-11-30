"""FastAPI 入口：QDII ETF 溢价监控。

@author jiaolin
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.snapshot import SnapshotService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="QDII ETF Premium Viewer", version="1.0.0")
snapshot_service = SnapshotService()

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/health")
def health() -> dict[str, str]:
    """服务健康检查。

    @return: 健康状态
    """
    return {"status": "ok"}


@app.get("/api/qdii-etf/premiums")
def qdii_etf_premiums() -> dict:
    """返回场内 QDII ETF 溢价/折价快照。

    @return: 含 market_open / updated_at / next_refresh_at / items 的快照
    """
    return snapshot_service.get_snapshot()


@app.get("/")
def index() -> FileResponse:
    """本地页面入口。

    @return: index.html
    """
    return FileResponse(STATIC_DIR / "index.html")
