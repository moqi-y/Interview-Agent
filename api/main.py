"""FastAPI 应用入口。

应用启动时（lifespan）：
1. 初始化 RAG 服务与会话管理器；
2. 读取 ``data/reference`` 下的参考资料并索引到向量库。

提供的接口：
- ``POST /upload/resume``    上传简历并重建简历向量
- ``POST /upload/reference`` 上传参考资料并增量索引
- ``POST /chat``             面试对话（基于 RAG）
- ``GET  /stats``            向量库统计
- ``GET  /health``           健康检查
"""

import os
from contextlib import asynccontextmanager

# 加载环境变量（需在导入配置前完成）
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.dependencies import SessionManager
from api.routes import chat, upload
from api.schemas import HealthResponse
from config import config
from services.rag import RAGService
from services.database import build_database
from utils.logger_handle import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化服务并索引参考资料。"""
    logger.info("FastAPI 应用启动中……")

    # 初始化 RAG 服务与会话管理器
    rag = RAGService()
    app.state.rag = rag
    app.state.database = build_database(config.get("storage", "database_url"))
    app.state.sessions = SessionManager(
        app.state.database, max_sessions=config.get("storage", "max_sessions")
    )

    # 启动时索引参考资料目录（可重复执行，先清后建）
    try:
        count = rag.index_reference_dir(rebuild=True)
        logger.info(f"启动索引完成，参考资料共 {count} 个片段")
    except Exception as e:
        # 索引失败不阻断服务启动（例如嵌入模型暂不可用）
        logger.error(f"启动索引参考资料失败：{e}")

    logger.info("FastAPI 应用启动完成")
    yield
    if hasattr(app.state, "database"):
        app.state.database.dispose()
    logger.info("FastAPI 应用关闭")


app = FastAPI(
    title="面试Agent API",
    description="基于 RAG 的企业级面试准备助手：上传简历与参考资料，进行智能面试对话。",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.get("api", "cors_origins"),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)

app.include_router(upload.router)
app.include_router(chat.router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """统一兜底，避免将内部堆栈和敏感配置返回给客户端。"""
    logger.exception("未处理的 API 异常：%s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请稍后重试"})


@app.get("/health", response_model=HealthResponse, tags=["system"], summary="健康检查")
def health() -> HealthResponse:
    """返回服务健康状态与当前模型信息。"""
    database_ok = getattr(app.state, "database", None)
    database_status = "ok" if database_ok is not None and database_ok.ping() else "unavailable"
    return HealthResponse(
        status="ok" if database_status == "ok" else "degraded",
        model_provider=config.get("model", "provider"),
        model=config.get("agent", "model"),
        database=database_status,
    )


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api.main:app", host=host, port=port, reload=False)
