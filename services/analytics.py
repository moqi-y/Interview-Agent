"""面试分析工具。

提供事件跟踪与简单的数据分析能力，用于记录面试准备过程中的
关键事件（如开始面试、回答问题、结束面试等），并支持汇总统计。
"""

from typing import Any, Optional

from langchain_core.tools import BaseTool

from config import config
from services.database import build_database
from utils.logger_handle import logger

# 事件数据存储文件（JSON Lines）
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
        database = build_database(config.get("storage", "database_url"))
        database.record_event(event_name, user_id, metadata or {})
        logger.info(f"已记录事件：{event_name}（用户：{user_id}）")

        # 简单统计：该用户累计触发的事件数量
        user_count = database.count_events(user_id)
        total_count = database.count_events()

        return (
            f"事件 '{event_name}' 已记录。"
            f"当前用户共有 {user_count} 条事件，全局共 {total_count} 条事件。"
        )

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        """异步接口：复用同步实现。"""
        return self._run(*args, **kwargs)
