"""文档加载工具。

负责把不同格式的文件（PDF、Word、TXT、Markdown）解析为
LangChain ``Document`` 列表，供 RAG 切分与向量化使用。
"""

import os
from typing import List

from langchain_core.documents import Document

from utils.logger_handle import logger

# 支持的文件扩展名
SUPPORTED_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".md", ".markdown"}


def is_supported(filename: str) -> bool:
    """判断文件是否为受支持的类型。"""
    ext = os.path.splitext(filename)[1].lower()
    return ext in SUPPORTED_EXTENSIONS


def load_file(file_path: str) -> List[Document]:
    """加载单个文件并返回 Document 列表。

    根据扩展名选择合适的加载器。加载失败时记录日志并返回空列表，
    以保证批量索引时单个坏文件不影响整体流程。
    """
    ext = os.path.splitext(file_path)[1].lower()
    filename = os.path.basename(file_path)

    try:
        if ext == ".pdf":
            from langchain_community.document_loaders import PyPDFLoader

            docs = PyPDFLoader(file_path).load()
        elif ext in (".doc", ".docx"):
            from langchain_community.document_loaders import Docx2txtLoader

            docs = Docx2txtLoader(file_path).load()
        else:  # .txt / .md / .markdown
            from langchain_community.document_loaders import TextLoader

            docs = TextLoader(file_path, encoding="utf-8").load()
    except Exception as e:
        logger.error(f"加载文件失败：{file_path}，原因：{e}")
        return []

    # 统一补充来源文件名元数据
    for d in docs:
        d.metadata["source_file"] = filename

    logger.info(f"已加载文件：{filename}，得到 {len(docs)} 个文档片段")
    return docs


def load_directory(directory: str) -> List[Document]:
    """加载目录下所有受支持的文件。"""
    documents: List[Document] = []
    if not os.path.isdir(directory):
        logger.warning(f"目录不存在：{directory}")
        return documents

    for name in sorted(os.listdir(directory)):
        path = os.path.join(directory, name)
        if os.path.isfile(path) and is_supported(name):
            documents.extend(load_file(path))

    logger.info(f"目录 {directory} 共加载 {len(documents)} 个文档片段")
    return documents
