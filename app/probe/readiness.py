"""Readiness (CNS 恢复状态) 评分引擎。

规则驱动、可解释、非 LLM 生成 — 与自调节引擎的安全性原则一致。

综合三项加权:
  - 睡眠总时长   (权重 0.40): 相对 8h 基准
  - 深睡比例     (权重 0.30): 相对 20% 基准
  - 静息心率偏离 (权重 0.30): 相对个人历史基线,偏高扣分

输出 0-100。分数越高代表 CNS 恢复越充分,可承受更高训练容量。
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.models.health import HealthMetrics

logger = get_logger(__name__)

# 基准值
_SLEEP_TARGET_MIN = 480.0   # 8h
_DEEP_RATIO_TARGET = 0.20   # 20%

_W_SLEEP = 0.40
_W_DEEP = 0.30
_W_RHR = 0.30


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _sleep_component(total_sleep_minutes: float) -> float:
    """睡眠时长得分: 达到/超过 8h 满分,不足按比例。"""
    return _clamp((total_sleep_minutes / _SLEEP_TARGET_MIN) * 100.0)


def _deep_component(deep_sleep_ratio: float) -> float:
    """深睡比例得分: 达到/超过 20% 满分。"""
    return _clamp((deep_sleep_ratio / _DEEP_RATIO_TARGET) * 100.0)


def _rhr_component(resting_heart_rate: float, baseline_rhr: float) -> float:
    """静息心率得分: 等于或低于基线满分;每高出基线 1 bpm 扣 5 分。

    RHR 升高是 CNS 疲劳/未恢复的经典信号。
    """
    delta = resting_heart_rate - baseline_rhr
    if delta <= 0:
        return 100.0
    return _clamp(100.0 - delta * 5.0)


def compute_readiness(metrics: HealthMetrics, baseline_rhr: float | None = None) -> float:
    """计算 Readiness 分数 (0-100)。

    baseline_rhr 为个人历史静息心率基线;缺失时退化为当日值 (即不因 RHR 扣分)。
    """
    base = baseline_rhr if baseline_rhr is not None else metrics.resting_heart_rate

    sleep_s = _sleep_component(metrics.total_sleep_minutes)
    deep_s = _deep_component(metrics.deep_sleep_ratio)
    rhr_s = _rhr_component(metrics.resting_heart_rate, base)

    score = _W_SLEEP * sleep_s + _W_DEEP * deep_s + _W_RHR * rhr_s
    final = round(_clamp(score), 1)
    logger.info(
        "Readiness=%.1f (sleep=%.0f deep=%.0f rhr=%.0f, baseline_rhr=%.1f)",
        final, sleep_s, deep_s, rhr_s, base,
    )
    return final


def metrics_from_sample(
    total_sleep_minutes: float,
    deep_sleep_minutes: float,
    resting_heart_rate: float,
) -> HealthMetrics:
    """由清洗后的原始字段构造 HealthMetrics (计算深睡比例)。"""
    ratio = deep_sleep_minutes / total_sleep_minutes if total_sleep_minutes > 0 else 0.0
    return HealthMetrics(
        total_sleep_minutes=total_sleep_minutes,
        deep_sleep_ratio=round(min(ratio, 1.0), 3),
        resting_heart_rate=resting_heart_rate,
    )
