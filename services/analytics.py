"""面试分析工具。

提供事件跟踪与简单的数据分析能力，用于记录面试准备过程中的
关键事件（如开始面试、回答问题、结束面试等），并支持汇总统计。
"""

from datetime import datetime
from typing import Any, Optional

from langchain_core.tools import BaseTool

from services.file_storage import FileStorage
from utils.logger_handle import logger

# 事件数据存储文件（JSON Lines）
_ANALYTICS_FILE = "analytics_events.jsonl"


class InterviewAnalyticsTool(BaseTool):
    """记录并分析面试相关事件。"""

    name: str = "interview_analytics"
    description: str = (
        "记录面试准备过程中的关键事件并进行数据分析。"
        "参数：event_name（事件名称，必填）、user_id（用户标识，可选）、"
        "metadata（附加信息字典，可选）。"
    )

    def _run(
        self,
        event_name: str,
        user_id: Optional[str] = None,
        metadata: Optional[dict] = None,
        **kwargs: Any,
    ) -> str:
        """记录一条事件并返回该用户的事件统计。"""
        storage = FileStorage()
        record = {
            "event_name": event_name,
            "user_id": user_id,
            "metadata": metadata or {},
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        storage.append_jsonl(_ANALYTICS_FILE, record)
        logger.info(f"已记录事件：{event_name}（用户：{user_id}）")

        # 简单统计：该用户累计触发的事件数量
        events = storage.read_jsonl(_ANALYTICS_FILE)
        if user_id is not None:
            user_events = [e for e in events if e.get("user_id") == user_id]
        else:
            user_events = events

        return (
            f"事件 '{event_name}' 已记录。"
            f"当前用户共有 {len(user_events)} 条事件，全局共 {len(events)} 条事件。"
        )

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        """异步接口：复用同步实现。"""
        return self._run(*args, **kwargs)
