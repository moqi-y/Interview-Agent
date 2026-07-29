"""RAG（检索增强生成）服务。

职责：
- 在应用启动时，将 ``data/reference`` 下的参考资料索引到向量库。
- 用户上传简历后，清除向量库中遗留的简历内容并重新索引新简历。
- 为对话提供基于简历与参考资料的相似度检索。

向量库使用 Chroma（持久化到磁盘），嵌入模型由配置模块根据
提供商（Ollama / OpenAI）实例化。简历与参考资料通过元数据
``source_type`` 区分（值为 ``resume`` 或 ``reference``）。
"""

import os
import threading
from typing import Dict, List, Tuple

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import config
from services.document_loader import load_directory, load_file
from utils.logger_handle import logger

SOURCE_RESUME = "resume"
SOURCE_REFERENCE = "reference"


class RAGService:
    """管理向量库的索引与检索。"""

    def __init__(self):
        rag_cfg = config.get_all()["rag"]
        self.resume_dir = rag_cfg["resume_dir"]
        self.reference_dir = rag_cfg["reference_dir"]
        self.persist_dir = rag_cfg["persist_dir"]
        self.collection_name = rag_cfg["collection_name"]
        self.top_k = rag_cfg["top_k"]
        self.max_upload_size = config.get("storage", "max_upload_size")

        os.makedirs(self.resume_dir, exist_ok=True)
        os.makedirs(self.reference_dir, exist_ok=True)
        os.makedirs(self.persist_dir, exist_ok=True)

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=rag_cfg["chunk_size"],
            chunk_overlap=rag_cfg["chunk_overlap"],
        )

        # 写操作加锁，避免上传/重建索引时并发冲突
        self._lock = threading.Lock()

        self.embeddings = config.get_embeddings()
        self.vectorstore = Chroma(
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
            persist_directory=self.persist_dir,
        )
        logger.info(
            f"RAG 服务已初始化，向量库目录：{self.persist_dir}，集合：{self.collection_name}"
        )

    # ---------- 内部工具 ----------

    def _split_and_tag(self, documents: List[Document], source_type: str) -> List[Document]:
        """切分文档并打上来源类型标签。"""
        splits = self.splitter.split_documents(documents)
        for s in splits:
            s.metadata["source_type"] = source_type
        return splits

    def _delete_by_source_type(self, source_type: str) -> None:
        """删除向量库中指定来源类型的全部内容。"""
        try:
            self.vectorstore._collection.delete(where={"source_type": source_type})
            logger.info(f"已清除向量库中来源类型为 '{source_type}' 的内容")
        except Exception as e:
            logger.error(f"清除向量库内容失败（{source_type}）：{e}")

    def _delete_by_source_file(self, filename: str) -> None:
        try:
            self.vectorstore._collection.delete(where={"source_file": filename})
        except Exception as e:
            logger.error(f"清除旧文件向量失败（{filename}）：{e}")

    def _count_by_source_type(self, source_type: str) -> int:
        try:
            res = self.vectorstore._collection.get(where={"source_type": source_type})
            return len(res.get("ids", []))
        except Exception:
            return 0

    # ---------- 索引操作 ----------

    def index_reference_dir(self, rebuild: bool = True) -> int:
        """索引参考资料目录。

        Args:
            rebuild: 为 True 时先清除已有参考资料内容，确保可重复执行。

        Returns:
            新增的文档片段数量。
        """
        with self._lock:
            if rebuild:
                self._delete_by_source_type(SOURCE_REFERENCE)

            documents = load_directory(self.reference_dir)
            if not documents:
                logger.info("参考资料目录为空，跳过索引")
                return 0

            splits = self._split_and_tag(documents, SOURCE_REFERENCE)
            self.vectorstore.add_documents(splits)
            logger.info(f"参考资料索引完成，新增 {len(splits)} 个片段")
            return len(splits)

    def add_reference_file(self, file_path: str) -> int:
        """增量索引单个新上传的参考资料文件。"""
        with self._lock:
            self._delete_by_source_file(os.path.basename(file_path))
            documents = load_file(file_path)
            if not documents:
                return 0
            splits = self._split_and_tag(documents, SOURCE_REFERENCE)
            self.vectorstore.add_documents(splits)
            logger.info(
                f"已索引参考资料文件：{os.path.basename(file_path)}，新增 {len(splits)} 个片段"
            )
            return len(splits)

    def reindex_resume(self, file_path: str) -> int:
        """重建简历索引：清除遗留简历内容后索引新简历。"""
        with self._lock:
            # 清除向量库中遗留的简历信息
            self._delete_by_source_type(SOURCE_RESUME)

            documents = load_file(file_path)
            if not documents:
                logger.warning(f"简历文件解析为空：{file_path}")
                return 0

            splits = self._split_and_tag(documents, SOURCE_RESUME)
            self.vectorstore.add_documents(splits)
            logger.info(
                f"简历索引完成：{os.path.basename(file_path)}，新增 {len(splits)} 个片段"
            )
            return len(splits)

    def clear_resume(self) -> None:
        """清除向量库中的全部简历内容。"""
        with self._lock:
            self._delete_by_source_type(SOURCE_RESUME)

    # ---------- 检索 ----------

    def retrieve(self, query: str, k: int = None, source_type: str = None) -> List[Document]:
        """按相似度检索文档片段。

        Args:
            query: 检索文本。
            k: 返回数量，默认使用配置中的 top_k。
            source_type: 可选，限定来源类型（resume / reference）。
        """
        k = k or self.top_k
        flt = {"source_type": source_type} if source_type else None
        try:
            return self.vectorstore.similarity_search(query, k=k, filter=flt)
        except Exception as e:
            logger.error(f"向量检索失败：{e}")
            return []

    def build_context(self, query: str) -> Tuple[str, List[str]]:
        """构建用于提示词的上下文：合并简历与参考资料的检索结果。

        Returns:
            (上下文文本, 命中的来源文件名列表)。
        """
        resume_docs = self.retrieve(query, source_type=SOURCE_RESUME)
        reference_docs = self.retrieve(query, source_type=SOURCE_REFERENCE)

        parts: List[str] = []
        sources: List[str] = []

        if resume_docs:
            parts.append("【候选人简历相关内容】")
            for d in resume_docs:
                parts.append(d.page_content.strip())
                src = d.metadata.get("source_file")
                if src and src not in sources:
                    sources.append(src)
        if reference_docs:
            parts.append("\n【面试参考资料相关内容】")
            for d in reference_docs:
                src = d.metadata.get("source_file", "未知来源")
                parts.append(f"(来源：{src})\n{d.page_content.strip()}")
                if src and src not in sources:
                    sources.append(src)

        return "\n".join(parts).strip(), sources

    def stats(self) -> Dict[str, int]:
        """返回向量库统计信息。"""
        return {
            "resume_chunks": self._count_by_source_type(SOURCE_RESUME),
            "reference_chunks": self._count_by_source_type(SOURCE_REFERENCE),
        }
