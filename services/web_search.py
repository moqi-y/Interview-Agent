"""面试信息搜索与文本处理工具。

包含：
- ``InterviewSearchTool``：基于内置知识库的面试信息检索。
- ``InterviewProcessingTool``：面试文本的摘要、评分与关键词提取。
- ``InterviewTools``：工具管理器，统一注册与调度各类工具。
"""

import re
from typing import Any, Dict, List

from langchain_core.tools import BaseTool

from services.analytics import InterviewAnalyticsTool
from services.file_storage import FileStorage
from utils.logger_handle import logger

# 内置的面试知识库：按主题归类的常见问题与要点
_KNOWLEDGE_BASE: Dict[str, List[str]] = {
    "technical": [
        "请介绍一下你最熟悉的编程语言及其特点。",
        "如何理解时间复杂度与空间复杂度？请举例说明。",
        "谈谈你对面向对象编程三大特性的理解。",
        "数据库索引的原理是什么？什么时候会失效？",
        "请描述一次你排查线上故障的完整过程。",
    ],
    "algorithm": [
        "如何在 O(n) 时间内找出数组中出现次数超过一半的元素？",
        "请实现一个 LRU 缓存，并说明其时间复杂度。",
        "二叉树的前序、中序、后序遍历有哪些实现方式？",
        "如何判断一个链表是否有环？",
    ],
    "system_design": [
        "如何设计一个高并发的短链接服务？",
        "谈谈缓存穿透、缓存击穿与缓存雪崩的区别与解决方案。",
        "如何设计一个分布式 ID 生成器？",
        "微服务架构下如何保证数据一致性？",
    ],
    "behavioral": [
        "请讲述一次你与团队成员产生分歧并最终解决的经历。",
        "你如何在压力下保证交付质量？",
        "描述一个你主动推动并落地的项目。",
        "你最大的优点和缺点分别是什么？",
    ],
}


class InterviewSearchTool(BaseTool):
    """检索面试问题、话题与最佳实践。"""

    name: str = "search_interview_info"
    description: str = (
        "搜索面试问题、话题和最佳实践。参数：query（检索关键词，必填）、"
        "max_results（返回结果数量，默认 5）。"
    )

    def _run(self, query: str, max_results: int = 5, **kwargs: Any) -> str:
        """根据关键词从内置知识库中检索相关面试问题。"""
        logger.info(f"搜索面试信息：query={query}, max_results={max_results}")
        query_lower = (query or "").lower()

        results: List[str] = []

        # 1) 主题命中：query 命中某个主题分类
        for topic, questions in _KNOWLEDGE_BASE.items():
            if topic in query_lower:
                results.extend(questions)

        # 2) 内容命中：在所有问题中按关键词匹配
        if not results:
            keywords = [k for k in re.split(r"\s+", query) if k]
            for questions in _KNOWLEDGE_BASE.values():
                for q in questions:
                    if any(kw in q for kw in keywords):
                        results.append(q)

        # 3) 兜底：返回技术类默认问题
        if not results:
            results = list(_KNOWLEDGE_BASE["technical"])

        # 去重并截断
        seen = set()
        unique_results = []
        for r in results:
            if r not in seen:
                seen.add(r)
                unique_results.append(r)
        unique_results = unique_results[: max(1, max_results)]

        formatted = "\n".join(f"{i}. {q}" for i, q in enumerate(unique_results, 1))
        return f"找到 {len(unique_results)} 条与 '{query}' 相关的面试信息：\n{formatted}"

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        return self._run(*args, **kwargs)


class InterviewFileTool(BaseTool):
    """读取面试相关文件与资料。"""

    name: str = "read_interview_file"
    description: str = (
        "读取面试相关文件和资料。参数：filename（位于 data/ 目录下的文件名，必填）。"
    )

    def _run(self, filename: str, **kwargs: Any) -> str:
        """读取指定文件内容并返回。"""
        logger.info(f"读取面试文件：{filename}")
        storage = FileStorage()
        content = storage.read_text(filename)
        if not content:
            return f"文件 '{filename}' 不存在或内容为空。"
        return f"文件 '{filename}' 内容（{len(content)} 字符）：\n{content}"

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        return self._run(*args, **kwargs)


class InterviewProcessingTool(BaseTool):
    """对面试文本进行摘要、评分与关键词提取。"""

    name: str = "process_interview_text"
    description: str = (
        "处理面试文本。参数：text（待处理文本，必填）、"
        "analysis_type（分析类型：summary 摘要 / score 评分 / keywords 关键词，默认 summary）。"
    )

    def _run(self, text: str, analysis_type: str = "summary", **kwargs: Any) -> str:
        """根据 analysis_type 对文本执行相应处理。"""
        logger.info(f"处理面试文本：analysis_type={analysis_type}")
        text = text or ""

        if analysis_type == "score":
            result = self._score(text)
        elif analysis_type == "keywords":
            result = self._keywords(text)
        else:
            result = self._summary(text)

        logger.info(f"文本处理完成：{result}")
        return result

    def _summary(self, text: str) -> str:
        """生成简单摘要：取首句并附带长度统计。"""
        sentences = re.split(r"[。.!?！？\n]", text)
        sentences = [s.strip() for s in sentences if s.strip()]
        head = sentences[0] if sentences else "（空文本）"
        return f"摘要：{head} ｜ 共 {len(sentences)} 句，{len(text)} 个字符。"

    def _score(self, text: str) -> str:
        """基于文本长度、句子数与表达多样性给出 0~1 的启发式评分。"""
        words = re.findall(r"[\w一-鿿]+", text)
        sentences = [s for s in re.split(r"[。.!?！？\n]", text) if s.strip()]
        if not words:
            return "评分：0.00 ｜ 文本为空，无法评估。"

        length_score = min(len(words) / 100.0, 1.0)  # 100 词及以上得满分
        diversity_score = len(set(words)) / len(words)  # 用词多样性
        structure_score = min(len(sentences) / 5.0, 1.0)  # 结构完整度

        score = round(0.4 * length_score + 0.3 * diversity_score + 0.3 * structure_score, 2)
        return (
            f"评分：{score:.2f} ｜ 词数 {len(words)}，句子数 {len(sentences)}，"
            f"用词多样性 {diversity_score:.2f}。"
        )

    def _keywords(self, text: str, top_n: int = 5) -> str:
        """基于词频提取关键词（过滤常见停用词）。"""
        stopwords = {"的", "了", "是", "我", "你", "他", "和", "与", "在", "我们", "the", "a", "an", "is", "to", "of", "and", "for"}
        words = [w for w in re.findall(r"[\w一-鿿]+", text) if w not in stopwords and len(w) > 1]
        if not words:
            return "关键词：（无）"

        freq: Dict[str, int] = {}
        for w in words:
            freq[w] = freq.get(w, 0) + 1

        top = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
        return "关键词：" + "、".join(f"{w}({c})" for w, c in top)

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        return self._run(*args, **kwargs)


class InterviewTools:
    """面试工具管理器：统一注册并调度各类工具。"""

    def __init__(self):
        self.tools: Dict[str, BaseTool] = {}
        self._register(InterviewSearchTool())
        self._register(InterviewFileTool())
        self._register(InterviewProcessingTool())
        self._register(InterviewAnalyticsTool())
        logger.info(f"已注册 {len(self.tools)} 个面试工具")

    def _register(self, tool: BaseTool) -> None:
        self.tools[tool.name] = tool

    def get_tool_names(self) -> List[str]:
        """返回所有已注册工具的名称列表。"""
        return list(self.tools.keys())

    def get_tools(self) -> List[BaseTool]:
        """返回所有工具实例，便于接入 LangChain Agent。"""
        return list(self.tools.values())

    def execute_tool(self, tool_name: str, **kwargs: Any) -> str:
        """按名称执行指定工具。"""
        tool = self.tools.get(tool_name)
        if tool is None:
            msg = f"未找到工具：{tool_name}，可用工具：{self.get_tool_names()}"
            logger.error(msg)
            return msg
        logger.info(f"执行工具：{tool_name}，参数：{kwargs}")
        return tool._run(**kwargs)
