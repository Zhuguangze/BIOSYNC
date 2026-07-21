"""Google Fit REST 异步客户端 — 数据探针核心。

数据链路: 华为 Watch GT5 -> Health Sync (桥接) -> Google Fit REST API。

Google Fit 通过 users/me/dataset:aggregate 端点按时间桶聚合数据,
时间窗口以「纳秒」为单位。本模块用 httpx.AsyncClient 拉取过去 N 天的:
  - 睡眠分段 (com.google.sleep.segment) -> 总时长 & 深睡时长
  - 静息心率 (com.google.heart_rate.bpm 聚合最小值近似)

注: 若无真实 token,fetch_* 会抛出 httpx 异常,由上层管道兜底插补。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.health import RawFitSample

logger = get_logger(__name__)

_BASE_URL = "https://www.googleapis.com/fitness/v1/users/me"
_AGG_URL = f"{_BASE_URL}/dataset:aggregate"

# Google Fit 睡眠分段 value.intVal 语义 (4/5/6 视为深睡)
_DEEP_SLEEP_STAGES = {4, 5, 6}
# 非清醒 (1=清醒) 均计入总睡眠
_AWAKE_STAGE = 1

_MS = 1
_NS_PER_MS = 1_000_000


def _to_ns(dt: datetime) -> int:
    return int(dt.timestamp() * 1000) * _NS_PER_MS


class GoogleFitClient:
    """异步 Google Fit 客户端。使用上下文管理器管理 httpx 会话。"""

    def __init__(self, access_token: str | None = None, timeout: float = 15.0):
        settings = get_settings()
        self._token = access_token or settings.google_fit_access_token
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "GoogleFitClient":
        self._client = httpx.AsyncClient(
            timeout=self._timeout,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        return self

    async def __aexit__(self, *exc) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _require_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("GoogleFitClient 未初始化 — 请使用 async with")
        return self._client

    async def _aggregate(self, data_type: str, start: datetime, end: datetime, bucket_ms: int) -> dict:
        payload = {
            "aggregateBy": [{"dataTypeName": data_type}],
            "bucketByTime": {"durationMillis": bucket_ms},
            "startTimeMillis": int(start.timestamp() * 1000),
            "endTimeMillis": int(end.timestamp() * 1000),
        }
        resp = await self._require_client().post(_AGG_URL, json=payload)
        resp.raise_for_status()
        return resp.json()

    async def fetch_daily_samples(self, days: int = 7) -> list[RawFitSample]:
        """拉取过去 days 天,每天一条聚合样本 (睡眠 + 静息心率)。

        任一字段抓取失败时置 None,交由清洗层插补,不中断整体流程。
        """
        end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        start = end - timedelta(days=days)
        day_ms = 24 * 60 * 60 * 1000

        sleep_by_day: dict[str, tuple[float, float]] = {}
        rhr_by_day: dict[str, float] = {}

        try:
            sleep_json = await self._aggregate("com.google.sleep.segment", start, end, day_ms)
            sleep_by_day = self._parse_sleep(sleep_json)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            logger.warning("拉取睡眠数据失败,将由插补层兜底: %s", exc)

        try:
            hr_json = await self._aggregate("com.google.heart_rate.bpm", start, end, day_ms)
            rhr_by_day = self._parse_rhr(hr_json)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            logger.warning("拉取心率数据失败,将由插补层兜底: %s", exc)

        samples: list[RawFitSample] = []
        for i in range(days):
            day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
            total, deep = sleep_by_day.get(day, (None, None))
            samples.append(
                RawFitSample(
                    date=day,
                    total_sleep_minutes=total,
                    deep_sleep_minutes=deep,
                    resting_heart_rate=rhr_by_day.get(day),
                )
            )
        return samples

    @staticmethod
    def _bucket_day(bucket: dict) -> str:
        start_ms = int(bucket["startTimeMillis"])
        return datetime.fromtimestamp(start_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")

    def _parse_sleep(self, data: dict) -> dict[str, tuple[float, float]]:
        """返回 {date: (total_minutes, deep_minutes)}。"""
        out: dict[str, tuple[float, float]] = {}
        for bucket in data.get("bucket", []):
            day = self._bucket_day(bucket)
            total_min = 0.0
            deep_min = 0.0
            for ds in bucket.get("dataset", []):
                for point in ds.get("point", []):
                    stage = point.get("value", [{}])[0].get("intVal")
                    seg_ms = (int(point["endTimeNanos"]) - int(point["startTimeNanos"])) / _NS_PER_MS
                    minutes = seg_ms / 1000 / 60
                    if stage == _AWAKE_STAGE:
                        continue
                    total_min += minutes
                    if stage in _DEEP_SLEEP_STAGES:
                        deep_min += minutes
            if total_min > 0:
                out[day] = (round(total_min, 1), round(deep_min, 1))
        return out

    def _parse_rhr(self, data: dict) -> dict[str, float]:
        """静息心率近似: 取当日心率聚合的最小 fpVal。"""
        out: dict[str, float] = {}
        for bucket in data.get("bucket", []):
            day = self._bucket_day(bucket)
            values: list[float] = []
            for ds in bucket.get("dataset", []):
                for point in ds.get("point", []):
                    for v in point.get("value", []):
                        if "fpVal" in v:
                            values.append(float(v["fpVal"]))
            if values:
                out[day] = round(min(values), 1)
        return out
