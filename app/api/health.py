"""健康检查路由 — 汇总三层记忆存储的连通性。"""
from fastapi import APIRouter

from app.db.milvus_client import MilvusConnection
from app.db.mongo import MongoConnection
from app.db.neo4j_client import Neo4jConnection

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    """存活探针。"""
    return {"status": "ok", "service": "biosync"}


@router.get("/health/deps")
async def health_deps() -> dict:
    """依赖就绪探针 — 检查三层记忆存储。"""
    mongo_ok = await MongoConnection.ping()
    neo4j_ok = await Neo4jConnection.ping()
    milvus_ok = await MilvusConnection.ping()

    all_ok = mongo_ok and neo4j_ok and milvus_ok
    return {
        "status": "ok" if all_ok else "degraded",
        "dependencies": {
            "mongodb": "up" if mongo_ok else "down",
            "neo4j": "up" if neo4j_ok else "down",
            "milvus": "up" if milvus_ok else "down",
        },
    }
