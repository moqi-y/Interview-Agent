"""API 请求与响应数据模型（Pydantic）。"""

from typing import List, Optional

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    """文件上传响应。"""

    filename: str = Field(..., description="保存后的文件名")
    saved_path: str = Field(..., description="文件保存路径")
    indexed_chunks: int = Field(..., description="本次索引到向量库的片段数量")
    message: str = Field(..., description="结果说明")


class ChatRequest(BaseModel):
    """对话请求。"""

    message: str = Field(..., min_length=1, max_length=10000, description="用户输入的消息")
    session_id: Optional[str] = Field(
        None, description="会话标识，不传则自动创建新会话"
    )
    use_rag: bool = Field(True, description="是否使用 RAG 检索简历与参考资料")


class ChatResponse(BaseModel):
    """对话响应。"""

    session_id: str = Field(..., description="会话标识")
    response: str = Field(..., description="AI 回复内容")
    used_context: bool = Field(..., description="本次回复是否使用了 RAG 上下文")
    sources: List[str] = Field(default_factory=list, description="命中的资料来源文件")


class StatsResponse(BaseModel):
    """向量库统计响应。"""

    resume_chunks: int
    reference_chunks: int


class HealthResponse(BaseModel):
    """健康检查响应。"""

    status: str
    model_provider: str
    model: str
    database: str = Field("unknown", description="结构化数据库状态")
