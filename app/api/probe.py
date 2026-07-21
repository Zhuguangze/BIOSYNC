"""数据探针路由 — 手动触发探针 & 查询当前状态。"""
from fastapi import APIRouter, HTTPException

from app.db.health_repo import HealthRepository
from app.db.readiness_graph_repo import ReadinessGraphRepository
from app.probe.pipeline import run_probe_once

router = APIRouter(prefix="/probe", tags=["probe"])


@router.post("/run")
async def trigger_probe(user_id: str = "default", days: int = 7) -> dict:
    """手动触发一次探针 (拉取 -> 清洗 -> 评分 -> 写入)。"""
    record = await run_probe_once(user_id=user_id, days=days)
    if record is None:
        raise HTTPException(status_code=502, detail="探针未获取到数据")
    return {
        "user_id": record.user_id,
        "readiness_score": record.calculated_readiness_score,
        "quality": record.quality.value,
        "imputed_fields": record.imputed_fields,
        "metrics": record.metrics.model_dump(),
    }


@router.get("/readiness/{user_id}")
async def get_readiness(user_id: str) -> dict:
    """查询用户当前 Readiness — 优先图谱当前状态,附最新时序记录。"""
    graph_state = await ReadinessGraphRepository.get_current_state(user_id)
    latest = await HealthRepository.get_latest(user_id)
    if graph_state is None and latest is None:
        raise HTTPException(status_code=404, detail="无该用户的 Readiness 记录")

    latest_out = None
    if latest:
        latest_out = {
            "timestamp": latest["timestamp"].isoformat(),
            "readiness_score": latest.get("calculated_readiness_score"),
            "metrics": latest.get("metrics"),
            "quality": latest.get("quality"),
        }
    return {"user_id": user_id, "current_state": graph_state, "latest_record": latest_out}
