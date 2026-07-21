"""数据探针管道 — 编排完整链路。

fetch (Google Fit) -> clean/impute -> compute readiness ->
persist (MongoDB 时序 + Neo4j 当前状态)。

对外暴露:
  - run_probe_once(): 执行一次完整探针
  - start_poller() / stop_poller(): asyncio 定时轮询后台任务
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.health_repo import HealthRepository
from app.db.readiness_graph_repo import ReadinessGraphRepository
from app.models.health import DataQuality, ReadinessRecord
from app.probe.google_fit_client import GoogleFitClient
from app.probe.imputation import clean_and_impute
from app.probe.readiness import compute_readiness, metrics_from_sample

logger = get_logger(__name__)


async def run_probe_once(user_id: str, days: int = 7) -> ReadinessRecord | None:
    """执行一次完整探针,返回最新一日的 Readiness 记录。"""
    settings = get_settings()

    # 1. 抓取原始时序 (失败字段为 None,不抛出)
    async with GoogleFitClient(settings.google_fit_access_token) as client:
        raw_samples = await client.fetch_daily_samples(days=days)

    if not raw_samples:
        logger.warning("探针未获取到任何样本 user=%s", user_id)
        return None

    # 2. 清洗 + 插补 + 离群平滑
    cleaned, imputed_matrix = clean_and_impute(raw_samples)

    # 3. 个人 RHR 基线 (取历史;首次运行退化为当日)
    baseline_rhr = await HealthRepository.recent_rhr_baseline(user_id)

    latest_record: ReadinessRecord | None = None
    for i, sample in enumerate(cleaned):
        metrics = metrics_from_sample(
            sample.total_sleep_minutes,
            sample.deep_sleep_minutes,
            sample.resting_heart_rate,
        )
        score = compute_readiness(metrics, baseline_rhr)

        imputed_fields = imputed_matrix[i]
        if len(imputed_fields) >= 3:
            quality = DataQuality.FALLBACK
        elif imputed_fields:
            quality = DataQuality.IMPUTED
        else:
            quality = DataQuality.RAW

        record = ReadinessRecord(
            user_id=user_id,
            timestamp=datetime.fromisoformat(sample.date).replace(tzinfo=timezone.utc),
            metrics=metrics,
            calculated_readiness_score=score,
            quality=quality,
            imputed_fields=imputed_fields,
        )
        # 4a. 写 MongoDB 时序 (每日幂等)
        await HealthRepository.upsert_readiness(record)
        latest_record = record

    # 4b. 最新一日状态写入 Neo4j 图谱
    if latest_record is not None:
        await ReadinessGraphRepository.update_current_state(
            user_id=user_id,
            cns_score=latest_record.calculated_readiness_score,
            resting_heart_rate=latest_record.metrics.resting_heart_rate,
            total_sleep_minutes=latest_record.metrics.total_sleep_minutes,
        )
        logger.info(
            "探针完成 user=%s readiness=%.1f quality=%s",
            user_id, latest_record.calculated_readiness_score, latest_record.quality.value,
        )
    return latest_record


class ProbePoller:
    """asyncio 定时轮询后台任务。"""

    def __init__(self, user_id: str = "default"):
        self._task: asyncio.Task | None = None
        self._user_id = user_id
        self._stop = asyncio.Event()

    async def _loop(self) -> None:
        interval = get_settings().google_fit_poll_interval_seconds
        logger.info("探针轮询启动: 每 %ds 一次", interval)
        while not self._stop.is_set():
            try:
                await run_probe_once(self._user_id)
            except Exception as exc:  # noqa: BLE001
                logger.error("探针轮询异常: %s", exc)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass  # 正常到点,继续下一轮

    def start(self) -> None:
        if self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task
            self._task = None
            logger.info("探针轮询已停止")
