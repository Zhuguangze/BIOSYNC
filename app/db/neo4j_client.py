"""Neo4j 客户端 — 知识图谱层。

使用官方 neo4j 异步驱动。四层图谱 (User/MuscleGroup/Exercise/Readiness)
的初始化 Cypher 见 app/db/graph_schema.py,将在 Phase 2 调用。
"""
from __future__ import annotations

from neo4j import AsyncDriver, AsyncGraphDatabase

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class Neo4jConnection:
    _driver: AsyncDriver | None = None

    @classmethod
    async def connect(cls) -> None:
        if cls._driver is not None:
            return
        settings = get_settings()
        cls._driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        await cls._driver.verify_connectivity()
        logger.info("Neo4j connected: %s", settings.neo4j_uri)

    @classmethod
    def driver(cls) -> AsyncDriver:
        if cls._driver is None:
            raise RuntimeError("Neo4jConnection not initialized — call connect() first")
        return cls._driver

    @classmethod
    async def ping(cls) -> bool:
        try:
            if cls._driver is None:
                return False
            await cls._driver.verify_connectivity()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j ping failed: %s", exc)
            return False

    @classmethod
    async def close(cls) -> None:
        if cls._driver is not None:
            await cls._driver.close()
            cls._driver = None
            logger.info("Neo4j connection closed")
