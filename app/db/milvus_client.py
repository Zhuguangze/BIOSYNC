"""Milvus 客户端 — 向量检索层 (RAG)。

pymilvus 目前主要提供同步 API,故连接操作在应用启动时用
asyncio.to_thread 包裹以避免阻塞事件循环。集合定义 (解剖学知识 /
历史主观感受 embeddings) 将在 Phase 3 RAG 引擎中建立。
"""
from __future__ import annotations

import asyncio

from pymilvus import connections, utility

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_ALIAS = "default"


class MilvusConnection:
    _connected: bool = False

    @classmethod
    async def connect(cls) -> None:
        if cls._connected:
            return
        settings = get_settings()

        def _do_connect() -> None:
            connections.connect(
                alias=_ALIAS,
                host=settings.milvus_host,
                port=str(settings.milvus_port),
            )

        await asyncio.to_thread(_do_connect)
        cls._connected = True
        logger.info("Milvus connected: %s:%s", settings.milvus_host, settings.milvus_port)

    @classmethod
    async def ping(cls) -> bool:
        try:
            if not cls._connected:
                return False
            # 轻量调用验证连通性
            await asyncio.to_thread(utility.list_collections, using=_ALIAS)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Milvus ping failed: %s", exc)
            return False

    @classmethod
    async def close(cls) -> None:
        if cls._connected:
            await asyncio.to_thread(connections.disconnect, _ALIAS)
            cls._connected = False
            logger.info("Milvus connection closed")
