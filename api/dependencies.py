"""API 共享依赖：会话管理与服务获取。"""

import threading
import uuid
from typing import Dict

from fastapi import Request

from agent.core import Agent
from services.rag import RAGService
from utils.logger_handle import logger


class SessionManager:
    """简单的内存会话管理器，按 session_id 维护独立的对话代理。

    生产环境可替换为 Redis 等外部存储以支持多实例与持久化。
    """

    def __init__(self, max_sessions: int = 1000):
        self._sessions: Dict[str, Agent] = {}
        self._lock = threading.Lock()
        self._max_sessions = max_sessions

    def get_or_create(self, session_id: str = None) -> tuple:
        """获取已有会话或创建新会话，返回 (session_id, Agent)。"""
        with self._lock:
            if session_id and session_id in self._sessions:
                return session_id, self._sessions[session_id]

            new_id = session_id or uuid.uuid4().hex
            # 容量保护：超出上限时淘汰最早创建的会话
            if len(self._sessions) >= self._max_sessions:
                oldest = next(iter(self._sessions))
                del self._sessions[oldest]
                logger.info(f"会话数达到上限，淘汰最早会话：{oldest}")

            agent = Agent()
            self._sessions[new_id] = agent
            logger.info(f"创建新会话：{new_id}")
            return new_id, agent

    def clear(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                return True
            return False


def get_rag(request: Request) -> RAGService:
    """从应用状态中获取 RAG 服务实例。"""
    return request.app.state.rag


def get_sessions(request: Request) -> SessionManager:
    """从应用状态中获取会话管理器。"""
    return request.app.state.sessions
