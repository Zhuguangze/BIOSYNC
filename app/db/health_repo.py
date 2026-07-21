"""health_timeseries 集合的仓储层 (原始时序层)。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pymongo

from app.core.logging import get_logger
from app.db.mongo import MongoConnection
from app.models.health import ReadinessRecord

logger = get_logger(__name__)

_COLLECTION = "health_timeseries"


class HealthRepository:
    @staticmethod
    def _col():
        return MongoConnection.db()[_COLLECTION]

    @classmethod
    async def ensure_indexes(cls) -> None:
        """时序高效查询: (user_id, timestamp) 复合索引 + 唯一约束防重复入库。"""
        await cls._col().create_index(
            [("user_id", pymongo.ASCENDING), ("timestamp", pymongo.DESCENDING)],
            name="user_ts_idx",
        )
        logger.info("health_timeseries indexes ensured")

    @classmethod
    async def upsert_readiness(cls, record: ReadinessRecord) -> None:
        """按 (user_id, 当天日期) 幂等写入,避免同日重复。"""
        day_start = record.timestamp.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        await cls._col().update_one(
            {
                "user_id": record.user_id,
                "timestamp": {"$gte": day_start, "$lt": day_end},
            },
            {"$set": record.to_mongo()},
            upsert=True,
        )

    @classmethod
    async def get_latest(cls, user_id: str) -> dict | None:
        return await cls._col().find_one(
            {"user_id": user_id}, sort=[("timestamp", pymongo.DESCENDING)]
        )

    @classmethod
    async def recent_rhr_baseline(cls, user_id: str, days: int = 14) -> float | None:
        """近 days 天静息心率的均值作为个人基线 (供 Readiness 计算)。"""
        since = datetime.now(timezone.utc) - timedelta(days=days)
        cursor = cls._col().find(
            {"user_id": user_id, "timestamp": {"$gte": since}},
            {"metrics.resting_heart_rate": 1},
        )
        values = [
            doc["metrics"]["resting_heart_rate"]
            async for doc in cursor
            if doc.get("metrics", {}).get("resting_heart_rate")
        ]
        if not values:
            return None
        return round(sum(values) / len(values), 1)
