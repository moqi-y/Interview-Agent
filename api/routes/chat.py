"""对话路由。

提供面试对话接口。当用户提出诸如「我在准备一场技术面试」之类的请求时，
代理会基于 RAG 向量库中的简历与参考资料生成有针对性的面试问题与指导。
"""

import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from api.dependencies import SessionManager, get_rag, get_sessions
from api.schemas import ChatRequest, ChatResponse, StatsResponse
from services.rag import RAGService
from utils.logger_handle import logger

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse, summary="面试对话")
def chat(
    payload: ChatRequest,
    rag: RAGService = Depends(get_rag),
    sessions: SessionManager = Depends(get_sessions),
) -> ChatResponse:
    """处理一次对话请求。

    流程：获取/创建会话 → （可选）RAG 检索简历与参考资料构建上下文
    → 代理生成回复。
    """
    session_id, agent = sessions.get_or_create(payload.session_id)

    context = ""
    sources: list = []
    if payload.use_rag:
        context, sources = rag.build_context(payload.message)

    logger.info(
        f"对话请求 session={session_id}，use_rag={payload.use_rag}，"
        f"命中来源={sources}"
    )

    response_text = agent.generate_response(
        payload.message,
        context=context or None,
    )

    return ChatResponse(
        session_id=session_id,
        response=response_text,
        used_context=bool(context),
        sources=sources,
    )


@router.post("/chat/stream", summary="面试对话（流式）")
def chat_stream(
    payload: ChatRequest,
    rag: RAGService = Depends(get_rag),
    sessions: SessionManager = Depends(get_sessions),
) -> StreamingResponse:
    """流式版面试对话，使用 Server-Sent Events (SSE) 逐段返回回复。

    事件序列：
    - ``event: meta``  首个事件，包含 session_id 与命中的 sources；
    - ``data: {...}``  多个文本增量事件，每个含 ``delta`` 字段；
    - ``event: done``  结束事件，含 session_id。

    前端可用 ``EventSource`` 或读取 ``text/event-stream`` 流来消费。
    """
    session_id, agent = sessions.get_or_create(payload.session_id)

    # 检索在流式开始前同步完成，便于先把来源信息发给前端
    context = ""
    sources: list = []
    if payload.use_rag:
        context, sources = rag.build_context(payload.message)

    logger.info(
        f"流式对话请求 session={session_id}，use_rag={payload.use_rag}，命中来源={sources}"
    )

    def event_stream():
        # 1) 元信息事件：会话与来源
        meta = {"session_id": session_id, "used_context": bool(context), "sources": sources}
        yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"

        # 2) 文本增量事件
        for delta in agent.stream_response(payload.message, context=context or None):
            yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"

        # 3) 结束事件
        yield f"event: done\ndata: {json.dumps({'session_id': session_id}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # 禁用 Nginx 等反向代理的缓冲，确保实时推送
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/chat/{session_id}", summary="清除会话")
def clear_session(
    session_id: str,
    sessions: SessionManager = Depends(get_sessions),
) -> dict:
    """清除指定会话的对话历史。"""
    removed = sessions.clear(session_id)
    return {"session_id": session_id, "removed": removed}


@router.get("/stats", response_model=StatsResponse, summary="向量库统计")
def stats(rag: RAGService = Depends(get_rag)) -> StatsResponse:
    """返回向量库中简历与参考资料的片段数量。"""
    s = rag.stats()
    return StatsResponse(**s)
