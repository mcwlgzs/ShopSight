"""ShopSight 配置模块。

使用 Pydantic Settings 从环境变量和 .env 文件加载配置，
涵盖 LLM、搜索、RAG、数据库、服务器及 Agent 行为等参数。
"""

from __future__ import annotations

from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类。支持从 .env 加载，忽略未声明字段。"""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 运行环境模式: production(生产), testing(测试), mock(模拟数据)
    environment: Literal["production", "testing", "mock"] = "mock"

    # 根据环境自动设置demo_mode
    @property
    def demo_mode(self) -> bool:
        return self.environment == "mock"

    # LLM 通用配置
    llm_api_key: str = "sk-mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    trend_agent_model: str = ""
    review_agent_model: str = ""
    competitor_agent_model: str = ""
    forum_host_model: str = ""

    # 网页搜索
    search_provider: Literal["mock", "serpapi", "tavily", "bing", "baidu", "google", "duckduckgo"] = "mock"
    serpapi_key: str = ""
    tavily_api_key: str = ""
    bing_api_key: str = ""
    baidu_api_key: str = ""
    baidu_secret_key: str = ""
    google_api_key: str = ""  # Google Custom Search JSON API key
    google_cse_id: str = ""   # Google Search Engine ID

    # RAG
    rag_chunk_size: int = 500
    rag_chunk_overlap: int = 80
    rag_top_k: int = 5
    rag_backend: Literal["qdrant", "in-memory-fallback"] = "qdrant"

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_prefix: str = "shopsight"

    # Embedding
    embedding_use_local: bool = True
    embedding_local_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    # 可选升级: "BAAI/bge-m3" (BGE-M3 更强语义理解)

    # Neo4j (Graph memory)
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = "shopsight"

    # Database - 使用临时目录下的文件
    database_url: str = "sqlite+aiosqlite:///shopsight.db"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Agent behavior
    max_forum_rounds: int = 2
    max_report_sections: int = 6
    report_mode: Literal["template", "react"] = "react"
    pipeline_timeout: int = 300

    # LLM 请求超时（秒）
    llm_request_timeout: int = 60

    # Redis 缓存
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_llm: int = 3600  # LLM 响应缓存时间（秒）
    cache_ttl_rag: int = 1800  # RAG 结果缓存时间（秒）
    cache_enabled: bool = True

    # Reranker 模型配置
    reranker_model: Literal["bge", "cohere", "none"] = "bge"
    reranker_top_k: int = 10  # Rerank 后保留的结果数

    # 多任务并发
    max_concurrent_tasks: int = 3  # 最大并发任务数

    # Celery 任务队列
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    @field_validator("max_forum_rounds")
    @classmethod
    def _clamp_rounds(cls, v: int) -> int:
        return max(1, min(v, 5))

    @field_validator("rag_chunk_size")
    @classmethod
    def _clamp_chunk(cls, v: int) -> int:
        return max(100, min(v, 2000))

    @field_validator("rag_top_k")
    @classmethod
    def _clamp_topk(cls, v: int) -> int:
        return max(1, min(v, 20))

    def get_agent_model(self, agent_name: str) -> str:
        """根据 Agent 名称返回对应模型，未配置则使用默认 llm_model。"""
        mapping = {
            "trend": self.trend_agent_model,
            "review": self.review_agent_model,
            "competitor": self.competitor_agent_model,
        }
        return mapping.get(agent_name, "") or self.llm_model

    def get_forum_host_model(self) -> str:
        """返回论坛主持人使用的模型。"""
        return self.forum_host_model or self.llm_model

    def get_environment_display(self) -> str:
        """获取环境显示名称"""
        env_map = {
            "production": "生产环境",
            "testing": "测试环境",
            "mock": "模拟数据模式"
        }
        return env_map.get(self.environment, "未知")


def get_settings() -> Settings:
    """获取单例配置实例，首次调用时加载并缓存。"""
    return Settings()
