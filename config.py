import os
from urllib.parse import urlparse
from typing import Dict, Any
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from utils.logger_handle import logger


class LangChainConfig:
    def __init__(self):
        self.config_data: Dict[str, Any] = {
            "agent": {
                "name": os.getenv("AGENT_NAME", "Interview Assistant"),
                "model": os.getenv("AI_MODEL", "gpt-4"),
                "temperature": float(os.getenv("AI_TEMPERATURE", "0.7")),
                "max_tokens": int(os.getenv("MAX_TOKENS", "1000")),
            "system_message": os.getenv(
                "SYSTEM_MESSAGE",
                "你是一个专业的面试助手，擅长进行技术面试。请使用中文回答问题，提供清晰、专业的指导，并评估候选人回答。"
            ),
            },
            "model": {
                "provider": os.getenv("MODEL_PROVIDER", "openai"),
                "api_key": os.getenv("OPENAI_API_KEY"),
                "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://192.168.1.59:11434"),
                "ollama_chat_model": os.getenv("OLLAMA_CHAT_MODEL", "qwen3:0.6b"),
                "ollama_embed_model": os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text"),
            },
            "interviewer": {
                "max_questions": int(os.getenv("MAX_QUESTIONS", "10")),
                "min_score": float(os.getenv("MIN_SCORE", "0.7")),
                "topic": os.getenv("INTERVIEW_TOPIC", "technical"),
            },
            "performance": {
                "max_conversation_length": int(os.getenv("MAX_CONVERSATION_LENGTH", "100")),
                "timeout_seconds": int(os.getenv("RESPONSE_TIMEOUT", "30")),
                "retry_count": int(os.getenv("MAX_RETRIES", "3")),
            },
            "rag": {
                "resume_dir": os.getenv("RESUME_DIR", "data/resume"),
                "reference_dir": os.getenv("REFERENCE_DIR", "data/reference"),
                "persist_dir": os.getenv("VECTORSTORE_DIR", "data/vectorstore"),
                "collection_name": os.getenv("VECTOR_COLLECTION", "interview_rag"),
                "chunk_size": int(os.getenv("RAG_CHUNK_SIZE", "800")),
                "chunk_overlap": int(os.getenv("RAG_CHUNK_OVERLAP", "120")),
                "top_k": int(os.getenv("RAG_TOP_K", "4")),
            },
            "storage": {
                "database_url": os.getenv("DATABASE_URL", "sqlite:///data/interview_agent.db"),
                "max_upload_size": int(os.getenv("MAX_UPLOAD_SIZE", str(10 * 1024 * 1024))),
                "max_sessions": int(os.getenv("MAX_SESSIONS", "1000")),
            },
            "api": {
                "cors_origins": [
                    origin.strip()
                    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
                    if origin.strip()
                ],
            },
        }
        
        self._validate_config()

    def _validate_config(self) -> None:
        provider = self.config_data["model"]["provider"]
        if provider not in {"openai", "ollama"}:
            raise ValueError("MODEL_PROVIDER 必须是 openai 或 ollama")
        if not 0 <= self.config_data["agent"]["temperature"] <= 2:
            raise ValueError("AI_TEMPERATURE 必须在 0 到 2 之间")
        rag = self.config_data["rag"]
        if rag["chunk_size"] <= 0 or not 0 <= rag["chunk_overlap"] < rag["chunk_size"]:
            raise ValueError("RAG_CHUNK_OVERLAP 必须大于等于 0 且小于 RAG_CHUNK_SIZE")
        storage = self.config_data["storage"]
        if storage["max_upload_size"] <= 0 or storage["max_sessions"] <= 0:
            raise ValueError("MAX_UPLOAD_SIZE 和 MAX_SESSIONS 必须是正数")
        if urlparse(storage["database_url"]).scheme not in {"sqlite", "mysql+pymysql", "mysql+mysqldb"}:
            raise ValueError("DATABASE_URL 仅支持 SQLite 或 MySQL SQLAlchemy URL")
        if provider == "openai" and not self.config_data["model"]["api_key"]:
            logger.warning("OPENAI_API_KEY 没有设置。请设置它以获得完整功能。")

    def get(self, section: str, key: str) -> Any:
        if section in self.config_data and key in self.config_data[section]:
            return self.config_data[section][key]
        return None

    def set(self, section: str, key: str, value: Any) -> None:
        if section not in self.config_data:
            self.config_data[section] = {}
        self.config_data[section][key] = value

    def get_all(self) -> Dict[str, Any]:
        return self.config_data

    def get_llm(self):
        provider = self.config_data["model"]["provider"]
        
        if provider == "ollama":
            ollama_base_url = self.config_data["model"]["ollama_base_url"]
            ollama_chat_model = self.config_data["model"]["ollama_chat_model"]
            return ChatOllama(
                model=ollama_chat_model,
                temperature=self.config_data["agent"]["temperature"],
                max_tokens=self.config_data["agent"]["max_tokens"],
                base_url=ollama_base_url,
                request_timeout=self.config_data["performance"]["timeout_seconds"]
            )
        else:
            return ChatOpenAI(
                model=self.config_data["agent"]["model"],
                temperature=self.config_data["agent"]["temperature"],
                max_tokens=self.config_data["agent"]["max_tokens"],
                openai_api_key=self.config_data["model"]["api_key"],
                openai_api_base=self.config_data["model"]["base_url"],
                request_timeout=self.config_data["performance"]["timeout_seconds"]
            )

    def get_embeddings(self):
        """根据提供商返回向量嵌入模型，供 RAG 向量库使用。"""
        provider = self.config_data["model"]["provider"]

        if provider == "ollama":
            return OllamaEmbeddings(
                model=self.config_data["model"]["ollama_embed_model"],
                base_url=self.config_data["model"]["ollama_base_url"],
            )
        else:
            return OpenAIEmbeddings(
                model=os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small"),
                openai_api_key=self.config_data["model"]["api_key"],
                openai_api_base=self.config_data["model"]["base_url"],
            )

    def get_system_message(self) -> SystemMessage:
        system_content = self.config_data["agent"]["system_message"]
        return SystemMessage(content=system_content)

    def save_to_env_file(self, env_path: str = ".env") -> None:
        env_keys = {
            ("agent", "name"): "AGENT_NAME",
            ("agent", "model"): "AI_MODEL",
            ("agent", "temperature"): "AI_TEMPERATURE",
            ("agent", "max_tokens"): "MAX_TOKENS",
            ("model", "provider"): "MODEL_PROVIDER",
            ("storage", "database_url"): "DATABASE_URL",
            ("storage", "max_upload_size"): "MAX_UPLOAD_SIZE",
            ("storage", "max_sessions"): "MAX_SESSIONS",
        }
        with open(env_path, "w", encoding="utf-8") as f:
            for (section, key), env_key in env_keys.items():
                f.write(f"{env_key}={self.config_data[section][key]}\n")
        logger.info(f"配置已保存到 {env_path}")


config = LangChainConfig()
