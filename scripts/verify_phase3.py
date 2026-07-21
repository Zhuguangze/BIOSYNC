"""Phase 3 纯逻辑验证 (无需数据库/LLM)。

覆盖: Epley e1RM、RPE 能力修正、调重方向 (加重/维持/减重)、
Readiness 二次收紧、杠铃片取整、趋势判断,以及 HashEmbedder 确定性。
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.apre_engine import (
    SetInput,
    Trend,
    capacity_e1rm,
    epley_e1rm,
    recommend_next_set,
)
from app.rag.embedder import HashEmbedder


def approx(a, b, tol=0.6):
    return abs(a - b) <= tol


def test_epley():
    # 100kg x 5 -> 100*(1+0.0333*5)=116.65
    assert approx(epley_e1rm(100, 5), 116.6), epley_e1rm(100, 5)
    # Epley 在 reps=1 时为 weight*(1+0.0333)=82.66 (公式固有特性,非 1RM 收敛)
    assert approx(epley_e1rm(80, 1), 82.7), epley_e1rm(80, 1)
    print("[OK] Epley e1RM")


def test_capacity_correction():
    # RPE 8 => RIR 2 => 等效 5+2=7 次 -> 能力高于 measured
    measured = epley_e1rm(100, 5)
    cap = capacity_e1rm(100, 5, 8.0)
    assert cap > measured, (cap, measured)
    print(f"[OK] RPE 能力修正 measured={measured} capacity={cap}")


def test_too_light_adds_weight():
    # RPE 6 (低于目标窗口) -> 加重
    rec = recommend_next_set(SetInput("卧推", 100, 5, 6.0))
    assert rec.next_weight > 100, rec.next_weight
    print(f"[OK] 太轻加重 -> {rec.next_weight}kg")


def test_in_window_holds():
    # RPE 8 处于 [7.5, 9] -> 维持 (取整后仍 ~100)
    rec = recommend_next_set(SetInput("卧推", 100, 5, 8.0))
    assert approx(rec.next_weight, 100, 2.5), rec.next_weight
    print(f"[OK] 窗口内维持 -> {rec.next_weight}kg")


def test_too_hard_reduces():
    # RPE 9.5 (高于上限) -> 减重
    rec = recommend_next_set(SetInput("深蹲", 140, 3, 9.5))
    assert rec.next_weight < 140, rec.next_weight
    print(f"[OK] 过重减重 -> {rec.next_weight}kg")


def test_low_readiness_tightens():
    # 同样 RPE 8,但 Readiness 40 -> 应比无 readiness 更低 + 减 1 次
    base = recommend_next_set(SetInput("深蹲", 140, 5, 8.0))
    low = recommend_next_set(SetInput("深蹲", 140, 5, 8.0), readiness_score=40)
    assert low.next_weight < base.next_weight, (low.next_weight, base.next_weight)
    assert low.next_reps == base.next_reps - 1, (low.next_reps, base.next_reps)
    print(f"[OK] 低 Readiness 收紧 -> {low.next_weight}kg x {low.next_reps}")


def test_trend():
    # 当日能力远超历史基线 -> UP
    rec = recommend_next_set(SetInput("硬拉", 200, 5, 8.0), historical_e1rm=180)
    assert rec.trend == Trend.UP, rec.trend
    print(f"[OK] 趋势判断 -> {rec.trend.value}")


def test_embedder_deterministic():
    emb = HashEmbedder()
    v1 = asyncio.run(emb.embed("深蹲 膝盖内扣"))
    v2 = asyncio.run(emb.embed("深蹲 膝盖内扣"))
    assert v1 == v2, "同文本向量应恒定"
    assert len(v1) == emb.dim
    # 归一化检查
    norm = sum(x * x for x in v1) ** 0.5
    assert approx(norm, 1.0, 0.01), norm
    print("[OK] HashEmbedder 确定性 + 归一化")


if __name__ == "__main__":
    test_epley()
    test_capacity_correction()
    test_too_light_adds_weight()
    test_in_window_holds()
    test_too_hard_reduces()
    test_low_readiness_tightens()
    test_trend()
    test_embedder_deterministic()
    print("\n全部通过 ✅")
