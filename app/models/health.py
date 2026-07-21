"""数据探针相关的 Pydantic 模型。

对应 MongoDB health_timeseries 集合的结构化文档。
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DataQuality(str, Enum):
    """标记该条记录的来源质量,便于下游判断可信度。"""
    RAW = "raw"                # 完整原始数据
    IMPUTED = "imputed"        # 部分字段经插补
    FALLBACK = "fallback"      # 全部字段缺失,使用历史均值兜底


class HealthMetrics(BaseModel):
    """单日聚合的生理指标 (对应 schema 中的 metrics 子文档)。"""
    total_sleep_minutes: float = Field(ge=0, le=1440)
    deep_sleep_ratio: float = Field(ge=0.0, le=1.0)
    resting_heart_rate: float = Field(ge=20, le=200)


class ReadinessRecord(BaseModel):
    """写入 MongoDB health_timeseries 的完整文档。"""
    user_id: str
    timestamp: datetime = Field(default_factory=_utcnow)
    metrics: HealthMetrics
    calculated_readiness_score: float = Field(ge=0, le=100)
    quality: DataQuality = DataQuality.RAW
    # 记录被插补的字段名,便于审计
    imputed_fields: list[str] = Field(default_factory=list)

    def to_mongo(self) -> dict:
        doc = self.model_dump()
        # Mongo 原生存 datetime 即可 (motor/pymongo 自动转 ISODate)
        return doc


class RawFitSample(BaseModel):
    """从 Google Fit 抓取、清洗前的单日原始样本 (任意字段可能为 None)。"""
    date: str  # YYYY-MM-DD
    total_sleep_minutes: float | None = None
    deep_sleep_minutes: float | None = None
    resting_heart_rate: float | None = None
