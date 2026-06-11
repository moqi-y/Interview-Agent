"""文件存储管理。

提供面试相关数据与文件的读写能力，统一使用 UTF-8 编码，
并以项目根目录下的 ``data/`` 作为默认存储位置。
"""

import json
import os
from typing import Any

from utils.logger_handle import logger


class FileStorage:
    """简单的本地文件存储工具。"""

    def __init__(self, base_dir: str = "data"):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def _path(self, filename: str) -> str:
        return os.path.join(self.base_dir, filename)

    def read_text(self, filename: str) -> str:
        """读取文本文件内容，文件不存在时返回空字符串。"""
        path = self._path(filename)
        if not os.path.exists(path):
            logger.warning(f"文件不存在：{path}")
            return ""
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def write_text(self, filename: str, content: str) -> str:
        """写入文本内容并返回文件路径。"""
        path = self._path(filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"已写入文件：{path}")
        return path

    def append_jsonl(self, filename: str, record: Any) -> None:
        """以 JSON Lines 形式追加一条记录，常用于事件/日志类数据。"""
        path = self._path(filename)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def read_jsonl(self, filename: str) -> list:
        """读取 JSON Lines 文件，返回记录列表。"""
        path = self._path(filename)
        if not os.path.exists(path):
            return []
        records = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
