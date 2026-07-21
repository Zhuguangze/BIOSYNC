"""Agent 工具集 (LangChain v1 @tool)。

LLM 通过 Function Calling 调用这些工具查询图谱与向量记忆,以及触发
确定性调重计算。工具本身不做训练决策生成 —— 调重数字来自 apre_engine。
"""
from __future__ import annotations

from langchain_core.tools import tool

from app.core.logging import get_logger
from app.db.exercise_repo import ExerciseRepository
from app.db.health_repo import HealthRepository
from app.db.readiness_graph_repo import ReadinessGraphRepository
from app.agent.session_memory import session_store
from app.engine.apre_engine import SetInput, recommend_next_set
from app.rag.injury_memory import InjuryMemoryRepository

logger = get_logger(__name__)

# 当前会话用户 (Phase 4 交互层会注入真实上下文;此处用默认单用户)
_injury_repo = InjuryMemoryRepository()


@tool
async def find_alternative_exercises(exercise: str) -> str:
    """当某个动作因疲劳、伤痛或器械不可用而需要替换时,查询它的替代动作及原因。

    Args:
        exercise: 动作名称,如 "硬拉"、"深蹲"。
    """
    alts = await ExerciseRepository.find_alternatives(exercise)
    if not alts:
        return f"未找到 {exercise} 的替代动作。"
    lines = [f"- {a['alternative']} (原因: {a['reason']})" for a in alts]
    return f"{exercise} 的替代动作:\n" + "\n".join(lines)


@tool
async def recall_injury_history(user_id: str, query: str) -> str:
    """在安排某动作前,召回用户过往关于该动作的主观感受或伤痛记录,用于风险提醒。

    Args:
        user_id: 用户 ID。
        query: 检索语句,通常是即将安排的动作名或部位,如 "深蹲 膝盖"。
    """
    try:
        hits = await _injury_repo.recall(user_id=user_id, query=query, top_k=3)
    except Exception as exc:  # noqa: BLE001
        logger.warning("伤痛记忆检索失败: %s", exc)
        return "暂无可用的历史记忆 (向量库未就绪)。"
    if not hits:
        return "未召回相关历史记录。"
    lines = [f"- [{h['exercise']}] {h['note']} (相关度 {h['score']})" for h in hits]
    return "召回的历史主观记录:\n" + "\n".join(lines)


@tool
async def compute_next_set(
    exercise: str,
    weight: float,
    reps: int,
    rpe: float,
    user_id: str = "default",
) -> str:
    """根据本组完成情况计算下一组的目标重量与次数 (确定性规则引擎)。

    这是唯一的调重来源 —— 不要自行编造重量。会自动结合用户历史 e1RM 基线
    与当日 CNS Readiness 状态。

    Args:
        exercise: 动作名称。
        weight: 本组使用重量 (kg)。
        reps: 本组完成次数。
        rpe: 本组主观疲劳度 (6~10)。
        user_id: 用户 ID。
    """
    # 当日 Readiness (若图谱有)
    readiness = None
    try:
        state = await ReadinessGraphRepository.get_current_state(user_id)
        if state:
            readiness = state.get("cns_score")
    except Exception:  # noqa: BLE001
        pass

    rec = recommend_next_set(
        current=SetInput(exercise=exercise, weight=weight, reps=reps, rpe=rpe),
        historical_e1rm=None,
        readiness_score=readiness,
    )

    # 记录本组到短期会话记忆 (累计组数/容量)
    session = session_store.record_set(user_id, exercise, weight, reps, rpe)

    return (
        f"动作: {rec.exercise}\n"
        f"本组 e1RM: {rec.measured_e1rm}kg | 真实能力 e1RM: {rec.capacity_e1rm}kg\n"
        f"状态趋势: {rec.trend.value}\n"
        f"下一组建议: {rec.next_weight}kg × {rec.next_reps} 次\n"
        f"依据: {rec.rationale}\n"
        f"本次训练累计: {session.set_count} 组 / {session.total_volume}kg 容量"
    )


@tool
async def get_readiness_status(user_id: str = "default") -> str:
    """查询用户当日 CNS 恢复状态 (Readiness score),用于判断整体训练容量。

    Args:
        user_id: 用户 ID。
    """
    state = await ReadinessGraphRepository.get_current_state(user_id)
    if not state:
        latest = await HealthRepository.get_latest(user_id)
        if not latest:
            return "暂无 Readiness 数据,请先运行数据探针。"
        return f"最新 Readiness: {latest.get('calculated_readiness_score')} (来自时序记录)"
    return (
        f"当前 Readiness (CNS): {state['cns_score']} | "
        f"静息心率 {state.get('resting_heart_rate')} | "
        f"睡眠 {state.get('total_sleep_minutes')} 分钟"
    )


# Agent 可用的全部工具
AGENT_TOOLS = [
    find_alternative_exercises,
    recall_injury_history,
    compute_next_set,
    get_readiness_status,
]
