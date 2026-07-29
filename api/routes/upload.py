"""文件上传路由。

提供两个独立的上传接口：
- ``POST /upload/resume``：上传简历，保存到 ``data/resume``，
  并清除向量库中遗留的简历内容后重新索引这份新简历。
- ``POST /upload/reference``：上传面试参考资料，保存到 ``data/reference``，
  并增量索引到向量库。
"""

import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from api.dependencies import get_rag
from api.schemas import UploadResponse
from services.document_loader import SUPPORTED_EXTENSIONS, is_supported
from services.rag import RAGService
from utils.logger_handle import logger

router = APIRouter(prefix="/upload", tags=["upload"])


def _safe_save(upload: UploadFile, target_dir: str, max_size: int) -> str:
    """安全地将上传文件保存到目标目录，返回保存路径。"""
    if not upload.filename:
        raise HTTPException(status_code=400, detail="未提供文件名")

    # 防止路径穿越，仅保留文件名部分
    filename = os.path.basename(upload.filename)

    if not is_supported(filename):
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型，仅支持：{sorted(SUPPORTED_EXTENSIONS)}",
        )

    os.makedirs(target_dir, exist_ok=True)
    save_path = os.path.join(target_dir, filename)

    temp_path = f"{save_path}.uploading"
    try:
        contents = upload.file.read(max_size + 1)
        if len(contents) > max_size:
            raise HTTPException(status_code=413, detail=f"文件不能超过 {max_size} 字节")
        with open(temp_path, "wb") as f:
            f.write(contents)
        os.replace(temp_path, save_path)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"保存上传文件失败：{e}")
        raise HTTPException(status_code=500, detail="保存文件失败")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        upload.file.close()

    logger.info(f"已保存上传文件：{save_path}")
    return save_path


@router.post("/resume", response_model=UploadResponse, summary="上传简历")
def upload_resume(
    file: UploadFile = File(..., description="简历文件（pdf/word/txt/md）"),
    rag: RAGService = Depends(get_rag),
) -> UploadResponse:
    """上传简历：保存文件，清除旧简历向量并重新索引新简历。"""
    save_path = _safe_save(file, rag.resume_dir, rag.max_upload_size)

    try:
        chunks = rag.reindex_resume(save_path)
    except Exception as e:
        logger.error(f"简历索引失败：{e}")
        raise HTTPException(status_code=500, detail="简历索引失败，请检查服务日志")

    return UploadResponse(
        filename=os.path.basename(save_path),
        saved_path=save_path,
        indexed_chunks=chunks,
        message="简历已上传，向量库已重建为最新简历。",
    )


@router.post("/reference", response_model=UploadResponse, summary="上传面试参考资料")
def upload_reference(
    file: UploadFile = File(..., description="参考资料文件（pdf/word/txt/md）"),
    rag: RAGService = Depends(get_rag),
) -> UploadResponse:
    """上传参考资料：保存文件并增量索引到向量库。"""
    save_path = _safe_save(file, rag.reference_dir, rag.max_upload_size)

    try:
        chunks = rag.add_reference_file(save_path)
    except Exception as e:
        logger.error(f"参考资料索引失败：{e}")
        raise HTTPException(status_code=500, detail="参考资料索引失败，请检查服务日志")

    return UploadResponse(
        filename=os.path.basename(save_path),
        saved_path=save_path,
        indexed_chunks=chunks,
        message="参考资料已上传并索引到向量库。",
    )
