"""BioSync FastAPI 应用入口。

在 lifespan 中初始化三层记忆存储连接,关闭时优雅释放。
Phase 1 仅暴露健康检查;后续阶段将挂载数据探针、自调节引擎与交互层路由。
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.agent import router as agent_router
from app.api.health import router as health_router
from app.api.probe import router as probe_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.db.graph_schema import init_graph_schema
from app.db.health_repo import HealthRepository
from app.db.milvus_client import MilvusConnection
from app.db.mongo import MongoConnection
from app.db.neo4j_client import Neo4jConnection
from app.probe.pipeline import ProbePoller
from app.rag.injury_memory import InjuryMemoryRepository

setup_logging()
logger = get_logger(__name__)

poller = ProbePoller()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)

    # 逐个连接,单点失败不阻断启动 (便于本地按需拉起部分容器调试)
    mongo_ok = neo4j_ok = milvus_ok = False
    for name, connect in (
        ("MongoDB", MongoConnection.connect),
        ("Neo4j", Neo4jConnection.connect),
        ("Milvus", MilvusConnection.connect),
    ):
        try:
            await connect()
            if name == "MongoDB":
                mongo_ok = True
            elif name == "Neo4j":
                neo4j_ok = True
            elif name == "Milvus":
                milvus_ok = True
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s connection failed at startup: %s", name, exc)

    # 初始化时序索引与图谱 schema (仅在对应存储可用时)
    if mongo_ok:
        try:
            await HealthRepository.ensure_indexes()
        except Exception as exc:  # noqa: BLE001
            logger.warning("MongoDB 索引初始化失败: %s", exc)
    if neo4j_ok:
        try:
            await init_graph_schema()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j 图谱初始化失败: %s", exc)
    if milvus_ok:
        try:
            await InjuryMemoryRepository().ensure_collection()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Milvus 集合初始化失败: %s", exc)

    # 启动探针定时轮询 (仅在有 Google Fit token 时)
    if settings.google_fit_access_token and mongo_ok:
        poller.start()
    else:
        logger.info("未配置 GOOGLE_FIT_ACCESS_TOKEN 或 Mongo 不可用,跳过自动轮询 (可手动 POST /probe/run)")

    yield

    await poller.stop()
    await MongoConnection.close()
    await Neo4jConnection.close()
    await MilvusConnection.close()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description="全息健身智能体 — 自调节多模态 AI Agent",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(health_router)
    app.include_router(probe_router)
    app.include_router(agent_router)
    return app


app = create_app()
