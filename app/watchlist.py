"""本地自选 ETF 列表持久化。

@author jiaolin
"""

from __future__ import annotations

import json
import re
from pathlib import Path

CODE_PATTERN = re.compile(r"^\d{6}$")


class WatchlistStore:
    """读写本地自选代码列表；空列表表示未配置自选。"""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> list[str]:
        """加载自选代码。

        @return: 去重后的 6 位代码列表；文件不存在时返回空列表
        """
        if not self._path.exists():
            return []
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        codes = raw.get("codes", []) if isinstance(raw, dict) else raw
        return self._normalize(codes)

    def save(self, codes: list[str] | None) -> list[str]:
        """保存自选代码。

        @param codes: 原始代码列表
        @return: 规范化后写入的代码列表
        """
        normalized = self._normalize(codes or [])
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps({"codes": normalized}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return normalized

    @staticmethod
    def _normalize(codes: list[str]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for code in codes:
            text = str(code).strip()
            if not CODE_PATTERN.match(text):
                continue
            if text in seen:
                continue
            seen.add(text)
            result.append(text)
        return result
