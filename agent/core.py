"""核心 Agent 类。

负责对话历史管理、消息路由与 AI 响应生成，支持流式与同步两种
输出模式。底层 LLM 由配置模块根据提供商（OpenAI / Ollama）实例化。
"""

import threading
from typing import Callable, Iterator, List, Optional, Sequence, Tuple

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from config import config
from utils.logger_handle import logger


class Agent:
    """面试对话代理。

    Attributes:
        name: 代理名称。
        model_name: 使用的模型名称。
        llm: 底层 LangChain LLM 实例。
        messages: 对话消息历史（不含系统消息）。
        has_api: 是否成功初始化了底层 LLM。
    """

    def __init__(
        self,
        name: Optional[str] = None,
        model_name: Optional[str] = None,
        initial_messages: Optional[Sequence[Tuple[str, str]]] = None,
        on_messages: Optional[Callable[[Sequence[Tuple[str, str]]], None]] = None,
    ):
        self.name = name or config.get("agent", "name")
        self.model_name = model_name or config.get("agent", "model")

        # 对话历史（HumanMessage / AIMessage 交替），系统消息单独维护
        self.messages: List[BaseMessage] = [
            HumanMessage(content=content) if role == "user" else AIMessage(content=content)
            for role, content in (initial_messages or [])
            if role in {"user", "assistant"}
        ]
        self._on_messages = on_messages
        self._lock = threading.RLock()
        self.system_message = config.get_system_message()

        # 性能配置：限制对话历史长度
        self.max_conversation_length = config.get("performance", "max_conversation_length") or 100

        # 初始化底层 LLM
        try:
            self.llm = config.get_llm()
            self.has_api = True
            logger.info(f"已初始化 LLM，提供商：{config.get('model', 'provider')}，模型：{self.model_name}")
        except Exception as e:
            self.llm = None
            self.has_api = False
            logger.error(f"LLM 初始化失败：{e}")

    def generate_response(
        self,
        user_input: str,
        stream_callback: Optional[Callable[[str], None]] = None,
        context: Optional[str] = None,
    ) -> str:
        """根据用户输入生成 AI 响应。

        Args:
            user_input: 用户输入文本。
            stream_callback: 流式回调函数，传入则启用流式输出，
                每收到一段内容即调用一次。
            context: 可选的 RAG 检索上下文（简历与参考资料）。传入后会
                附加到用户消息前，引导模型基于这些资料进行提问/回答。

        Returns:
            完整的 AI 响应文本。
        """
        with self._lock:
            if not self.has_api or self.llm is None:
                warning = "LLM 未正确初始化，无法生成响应。请检查模型配置。"
                logger.warning(warning)
                return warning

            request_messages = self._prepare_request(user_input, context)
            response_text = ""
            try:
                if stream_callback and hasattr(self.llm, "stream"):
                    for chunk in self.llm.stream(request_messages):
                        content = getattr(chunk, "content", "") or ""
                        if content:
                            response_text += content
                            stream_callback(content)
                else:
                    response = self.llm.invoke(request_messages)
                    response_text = getattr(response, "content", "") or ""
            except Exception as e:
                logger.exception("生成响应时发生错误")
                return f"生成响应时发生错误：{e}"

            self._finalize_response(response_text)
            return response_text

    def stream_response(
        self,
        user_input: str,
        context: Optional[str] = None,
    ) -> Iterator[str]:
        """以生成器形式逐段产出 AI 响应，适配 HTTP 流式输出。

        每次 yield 一段文本增量；生成结束后将完整响应写入对话历史。

        Args:
            user_input: 用户输入文本。
            context: 可选的 RAG 检索上下文（简历与参考资料）。

        Yields:
            响应文本增量片段。
        """
        with self._lock:
            if not self.has_api or self.llm is None:
                warning = "LLM 未正确初始化，无法生成响应。请检查模型配置。"
                logger.warning(warning)
                yield warning
                return

            request_messages = self._prepare_request(user_input, context)
            response_text = ""
            try:
                if hasattr(self.llm, "stream"):
                    for chunk in self.llm.stream(request_messages):
                        content = getattr(chunk, "content", "") or ""
                        if content:
                            response_text += content
                            yield content
                else:
                    response = self.llm.invoke(request_messages)
                    response_text = getattr(response, "content", "") or ""
                    yield response_text
            except Exception as e:
                logger.exception("生成响应时发生错误")
                yield f"生成响应时发生错误：{e}"
                return

            self._finalize_response(response_text)

    def _prepare_request(self, user_input: str, context: Optional[str]) -> List[BaseMessage]:
        """记录用户消息并构造发送给模型的消息列表（含可选 RAG 上下文）。"""
        # 记录用户消息（仅记录用户原始输入，上下文不污染历史）
        self.messages.append(HumanMessage(content=user_input))
        logger.info(f"收到用户输入：{user_input}")

        # 若提供了 RAG 上下文，构造一条临时的增强消息发送给模型
        augmented_input = user_input
        if context:
            augmented_input = (
                "请参考以下检索到的资料来回答。若资料与问题相关，"
                "请基于资料中的候选人简历与面试参考资料进行有针对性的提问或评估；"
                "若资料不足，可结合通用面试知识作答。\n\n"
                f"===== 检索资料开始 =====\n{context}\n===== 检索资料结束 =====\n\n"
                f"用户请求：{user_input}"
            )

        # 系统消息 + 历史；最后一条用户消息替换为增强后的内容，历史保持原样
        return [self.system_message] + self.messages[:-1] + [HumanMessage(content=augmented_input)]

    def _finalize_response(self, response_text: str) -> None:
        """将完整 AI 响应写入对话历史并裁剪。"""
        self.messages.append(AIMessage(content=response_text))
        self._trim_history()
        if self._on_messages:
            self._on_messages(
                [("user" if isinstance(m, HumanMessage) else "assistant", str(m.content)) for m in self.messages]
            )
        logger.info("已生成 AI 响应")

    def _trim_history(self) -> None:
        """裁剪过长的对话历史，避免超出上下文与性能限制。"""
        if len(self.messages) > self.max_conversation_length:
            overflow = len(self.messages) - self.max_conversation_length
            self.messages = self.messages[overflow:]
            logger.info(f"对话历史超出上限，已裁剪 {overflow} 条早期消息")

    def get_history(self) -> List[BaseMessage]:
        """返回当前对话历史。"""
        return self.messages

    def clear_history(self) -> None:
        """清空对话历史。"""
        self.messages = []
        logger.info("对话历史已清空")

    def get_conversation_summary(self) -> str:
        """返回对话摘要信息。"""
        human_count = sum(1 for m in self.messages if isinstance(m, HumanMessage))
        ai_count = sum(1 for m in self.messages if isinstance(m, AIMessage))
        return (
            f"代理 {self.name} 共进行了 {human_count} 轮提问，"
            f"生成了 {ai_count} 条回复，历史消息总数：{len(self.messages)}。"
        )

    def __repr__(self) -> str:
        return f"Agent(name={self.name}, model={self.model_name}, messages={len(self.messages)})"
