"""短期会话记忆 (Session Memory)。

记录当前这次训练已完成的组数与总容量 (tonnage = Σ weight×reps)。
训练结束时可沉淀汇总,然后清空。内存级存储,按 user_id 隔离。

注: 生产多实例部署时应换成 Redis;此处满足单实例交互闭环需求。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class CompletedSet:
    exercise: str
    weight: float
    reps: int
    rpe: float
    ts: float = field(default_factory=time.time)

    @property
    def volume(self) -> float:
        return self.weight * self.reps


@dataclass
class WorkoutSession:
    user_id: str
    started_at: float = field(default_factory=time.time)
    sets: list[CompletedSet] = field(default_factory=list)

    @property
    def total_volume(self) -> float:
        return round(sum(s.volume for s in self.sets), 1)

    @property
    def set_count(self) -> int:
        return len(self.sets)

    def per_exercise_volume(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for s in self.sets:
            out[s.exercise] = round(out.get(s.exercise, 0.0) + s.volume, 1)
        return out


class SessionMemoryStore:
    """按 user_id 管理当前训练会话。"""

    def __init__(self):
        self._sessions: dict[str, WorkoutSession] = {}

    def get_or_start(self, user_id: str) -> WorkoutSession:
        if user_id not in self._sessions:
            self._sessions[user_id] = WorkoutSession(user_id=user_id)
            logger.info("新训练会话开始: user=%s", user_id)
        return self._sessions[user_id]

    def record_set(self, user_id: str, exercise: str, weight: float, reps: int, rpe: float) -> WorkoutSession:
        session = self.get_or_start(user_id)
        session.sets.append(CompletedSet(exercise=exercise, weight=weight, reps=reps, rpe=rpe))
        logger.info(
            "记录组: user=%s %s %.1fkg×%d (会话累计 %d 组 / %.1fkg 容量)",
            user_id, exercise, weight, reps, session.set_count, session.total_volume,
        )
        return session

    def summary(self, user_id: str) -> dict | None:
        session = self._sessions.get(user_id)
        if session is None:
            return None
        return {
            "user_id": user_id,
            "set_count": session.set_count,
            "total_volume": session.total_volume,
            "per_exercise": session.per_exercise_volume(),
        }

    def end_session(self, user_id: str) -> dict | None:
        """结束并清空会话,返回汇总 (供沉淀到长期存储)。"""
        summary = self.summary(user_id)
        self._sessions.pop(user_id, None)
        if summary:
            logger.info("训练会话结束: user=%s %d 组 %.1fkg", user_id, summary["set_count"], summary["total_volume"])
        return summary


# 全局单例
session_store = SessionMemoryStore()
