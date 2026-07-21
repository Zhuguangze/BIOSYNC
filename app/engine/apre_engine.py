"""APRE (Auto-Regulating Progressive Resistance Exercise) 调重引擎。

核心安全原则: 所有重量/容量计算由此确定性规则引擎完成,LLM 只负责
意图识别与参数提取,绝不直接生成训练重量。

公式基准:
  预计极限重量 e1RM = weight × (1 + 0.0333 × reps)   [Epley 公式]

自调节逻辑:
  1. 由本组 (weight, reps) 反推当日实测 e1RM。
  2. 结合本组 RPE 估算「距离力竭还剩几次」(RIR = 10 - RPE),
     修正得到真实能力 e1RM (RPE<10 说明尚有余力,能力更高)。
  3. 对比历史 e1RM 基线判断当日状态 (超出/持平/下滑)。
  4. 依据 RPE 区间给出下一组目标重量与次数调整。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.core.logging import get_logger

logger = get_logger(__name__)

_EPLEY_COEF = 0.0333

# 目标 RPE 窗口 — 硬核增肌/力量常用 7.5~9
_TARGET_RPE_LOW = 7.5
_TARGET_RPE_HIGH = 9.0

# 单次调整的重量步进上限 (%),避免规则给出激进跳变
_MAX_STEP_PCT = 0.10


class Trend(str, Enum):
    UP = "up"          # 当日能力超基线
    STABLE = "stable"
    DOWN = "down"      # 当日能力下滑 (疲劳/未恢复)


@dataclass
class SetInput:
    exercise: str
    weight: float          # kg
    reps: int
    rpe: float             # 主观疲劳度 6~10


@dataclass
class Recommendation:
    exercise: str
    measured_e1rm: float           # 本组反推的 e1RM
    capacity_e1rm: float           # RPE 修正后的真实能力 e1RM
    next_weight: float             # 下一组建议重量 (kg)
    next_reps: int                 # 下一组建议次数
    trend: Trend
    rationale: str                 # 规则解释 (供 LLM 包装成自然语言)


def epley_e1rm(weight: float, reps: int) -> float:
    """Epley 公式反推 e1RM。reps=1 时即为 weight。"""
    if reps <= 0:
        raise ValueError("reps 必须 >= 1")
    return round(weight * (1 + _EPLEY_COEF * reps), 1)


def _reps_at_rpe(actual_reps: int, rpe: float) -> float:
    """将本组等效换算到「力竭时可完成的总次数」。

    RIR (Reps In Reserve) = 10 - RPE。真实力竭次数 = actual_reps + RIR。
    """
    rir = max(0.0, 10.0 - rpe)
    return actual_reps + rir


def capacity_e1rm(weight: float, reps: int, rpe: float) -> float:
    """由 RPE 修正得到当日真实能力 e1RM。

    RPE<10 表示尚有余力,按力竭等效次数外推,得到更高的能力估计。
    """
    equivalent_reps = _reps_at_rpe(reps, rpe)
    return round(weight * (1 + _EPLEY_COEF * equivalent_reps), 1)


def _clamp_step(current: float, target: float) -> float:
    """限制单次重量调整幅度不超过 ±_MAX_STEP_PCT。"""
    max_up = current * (1 + _MAX_STEP_PCT)
    max_down = current * (1 - _MAX_STEP_PCT)
    return max(max_down, min(max_up, target))


def _round_to_plate(weight: float, increment: float = 2.5) -> float:
    """就近取整到可用杠铃片增量 (默认 2.5kg)。"""
    return round(weight / increment) * increment


def recommend_next_set(
    current: SetInput,
    historical_e1rm: float | None = None,
    readiness_score: float | None = None,
) -> Recommendation:
    """核心调重决策。

    Args:
        current: 本组实际完成情况。
        historical_e1rm: 该动作历史 e1RM 基线 (无则用本组能力值)。
        readiness_score: 当日 CNS Readiness (0~100),偏低时收紧目标。
    """
    measured = epley_e1rm(current.weight, current.reps)
    capacity = capacity_e1rm(current.weight, current.reps, current.rpe)

    baseline = historical_e1rm if historical_e1rm is not None else capacity

    # 趋势判断 (±3% 视为持平)
    ratio = capacity / baseline if baseline > 0 else 1.0
    if ratio >= 1.03:
        trend = Trend.UP
    elif ratio <= 0.97:
        trend = Trend.DOWN
    else:
        trend = Trend.STABLE

    # ── 依据 RPE 决定下一组方向 ──────────────────────────
    next_weight = current.weight
    next_reps = current.reps
    reasons: list[str] = []

    if current.rpe < _TARGET_RPE_LOW:
        # 太轻松 -> 加重
        target = current.weight * 1.05
        next_weight = _clamp_step(current.weight, target)
        reasons.append(f"RPE {current.rpe} 低于目标下限 {_TARGET_RPE_LOW},加重约 5%")
    elif current.rpe > _TARGET_RPE_HIGH:
        # 过于接近力竭 -> 减重保护
        target = current.weight * 0.93
        next_weight = _clamp_step(current.weight, target)
        reasons.append(f"RPE {current.rpe} 高于目标上限 {_TARGET_RPE_HIGH},减重约 7% 保护")
    else:
        reasons.append(f"RPE {current.rpe} 处于目标窗口 [{_TARGET_RPE_LOW}, {_TARGET_RPE_HIGH}],维持重量")

    # ── Readiness 二次收紧 (CNS 未恢复时压制容量) ─────────
    if readiness_score is not None and readiness_score < 50:
        next_weight *= 0.95
        next_reps = max(1, next_reps - 1)
        reasons.append(f"Readiness {readiness_score:.0f} 偏低,额外下调 5% 并减 1 次,降低 CNS 负荷")

    next_weight = _round_to_plate(max(next_weight, 0.0))

    rec = Recommendation(
        exercise=current.exercise,
        measured_e1rm=measured,
        capacity_e1rm=capacity,
        next_weight=next_weight,
        next_reps=next_reps,
        trend=trend,
        rationale="; ".join(reasons),
    )
    logger.info(
        "调重 %s: measured=%.1f capacity=%.1f -> 下组 %.1fkg×%d (%s)",
        current.exercise, measured, capacity, next_weight, next_reps, trend.value,
    )
    return rec
