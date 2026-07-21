"""集中式配置管理 — 所有环境变量在此处加载并做类型校验。

使用 pydantic-settings，运行时从环境变量 / .env 文件读取。
"""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── 应用 ────────────────────────────────────────────────
    app_name: str = "BioSync"
    app_env: str = Field(default="development")
    debug: bool = Field(default=True)

    # ── MongoDB (原始时序层) ─────────────────────────────────
    mongo_uri: str = Field(default="mongodb://biosync:biosync_dev_pwd@localhost:27017/biosync?authSource=admin")
    mongo_db: str = Field(default="biosync")

    # ── Neo4j (知识图谱层) ───────────────────────────────────
    neo4j_uri: str = Field(default="bolt://localhost:7687")
    neo4j_user: str = Field(default="neo4j")
    neo4j_password: str = Field(default="biosync_dev_pwd")

    # ── Milvus (向量检索层) ──────────────────────────────────
    milvus_host: str = Field(default="localhost")
    milvus_port: int = Field(default=19530)

    # ── LLM ─────────────────────────────────────────────────
    # llm_base_url 非空时走 OpenAI 兼容端点 (LiteLLM 代理),否则用原生 provider
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="glm5.2")
    llm_base_url: str = Field(default="")

    # ── Google Fit (数据探针) ────────────────────────────────
    google_fit_access_token: str = Field(default="")
    google_fit_poll_interval_seconds: int = Field(default=3600)

    # ── 语音转文本 (STT) ─────────────────────────────────────
    stt_model_size: str = Field(default="base")   # tiny/base/small/medium/large-v3
    stt_language: str = Field(default="zh")


@lru_cache
def get_settings() -> Settings:
    """单例式配置获取，避免重复解析。"""
    return Settings()
