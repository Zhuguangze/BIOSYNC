"""MongoDB 客户端 — 原始时序层 (health_timeseries / training_logs)。

使用 motor 提供 asyncio 支持。Phase 1 仅建立连接与健康检查,
集合 Schema 校验与索引将在 Phase 2 数据管道中完善。
"""
from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class MongoConnection:
    _client: AsyncIOMotorClient | None = None

    @classmethod
    async def connect(cls) -> None:
        if cls._client is not None:
            return
        settings = get_settings()
        cls._client = AsyncIOMotorClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)
        # 触发一次实际连接以尽早暴露错误
        await cls._client.admin.command("ping")
        logger.info("MongoDB connected: %s", settings.mongo_db)

    @classmethod
    def db(cls) -> AsyncIOMotorDatabase:
        if cls._client is None:
            raise RuntimeError("MongoConnection not initialized — call connect() first")
        return cls._client[get_settings().mongo_db]

    @classmethod
    async def ping(cls) -> bool:
        try:
            if cls._client is None:
                return False
            await cls._client.admin.command("ping")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("MongoDB ping failed: %s", exc)
            return False

    @classmethod
    async def close(cls) -> None:
        if cls._client is not None:
            cls._client.close()
            cls._client = None
            logger.info("MongoDB connection closed")
