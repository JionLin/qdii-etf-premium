"""FastAPI 入口：QDII ETF 溢价监控。

@author jiaolin
"""

from __future__ import annotations

import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.notify import NotifyService
from app.snapshot import SnapshotService
from app.watchlist import WatchlistStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"
DATA_DIR = ROOT_DIR / "data"

load_dotenv(ROOT_DIR / ".env")

watchlist_store = WatchlistStore(DATA_DIR / "watchlist.json")
notify_service = NotifyService(
    state_path=DATA_DIR / "notify_state.json",
    watchlist_path=DATA_DIR / "watchlist.json",
)
snapshot_service = SnapshotService(notify_service=notify_service)

app = FastAPI(title="QDII ETF Premium Viewer", version="1.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class WatchlistPayload(BaseModel):
    """自选代码请求体。"""

    codes: list[str] = Field(default_factory=list)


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


@app.get("/api/watchlist")
def get_watchlist() -> dict[str, list[str]]:
    """读取本地自选列表。

    @return: codes；空列表表示未配置自选
    """
    return {"codes": watchlist_store.load()}


@app.put("/api/watchlist")
def put_watchlist(payload: WatchlistPayload) -> dict[str, list[str]]:
    """保存本地自选列表。

    @param payload: 含 codes 的请求体
    @return: 规范化后的 codes
    """
    codes = watchlist_store.save(payload.codes)
    return {"codes": codes}


@app.get("/")
def index() -> FileResponse:
    """本地页面入口。

    @return: index.html
    """
    return FileResponse(STATIC_DIR / "index.html")
