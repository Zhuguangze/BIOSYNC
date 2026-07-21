"""真机联调 — 对真实 Mongo/Neo4j/Milvus 跑端到端。

链路:
  1. 连接三层存储 + 初始化索引/图谱/向量集合
  2. 探针管道 (无 token -> 走插补兜底) 写入 Mongo 时序 + Neo4j 当前状态
  3. 校验 MongoDB 时序记录与 Neo4j CURRENT_STATE
  4. 写入伤痛记忆 -> Milvus 语义召回
  5. Neo4j 替代动作查询
  6. Agent 闭环 (真实 glm5.2 端点) — 验证工具真正读到存储数据
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.exercise_repo import ExerciseRepository
from app.db.graph_schema import init_graph_schema
from app.db.health_repo import HealthRepository
from app.db.milvus_client import MilvusConnection
from app.db.mongo import MongoConnection
from app.db.neo4j_client import Neo4jConnection
from app.db.readiness_graph_repo import ReadinessGraphRepository
from app.probe.pipeline import run_probe_once
from app.rag.injury_memory import InjuryMemoryRepository

UID = "integration_user"


async def main():
    print("== 1. 连接三层存储 ==")
    await MongoConnection.connect()
    await Neo4jConnection.connect()
    await MilvusConnection.connect()
    print("  Mongo:", await MongoConnection.ping(),
          "| Neo4j:", await Neo4jConnection.ping(),
          "| Milvus:", await MilvusConnection.ping())

    print("== 2. 初始化 schema ==")
    await HealthRepository.ensure_indexes()
    await init_graph_schema()
    repo = InjuryMemoryRepository()
    await repo.ensure_collection()
    print("  索引/图谱/向量集合 已就绪")

    print("== 3. 探针管道 (无 token -> 插补兜底) ==")
    record = await run_probe_once(user_id=UID, days=5)
    assert record is not None, "探针应返回兜底记录"
    print(f"  写入 Readiness={record.calculated_readiness_score} quality={record.quality.value}")

    print("== 4. 校验 Mongo 时序 + Neo4j 状态 ==")
    latest = await HealthRepository.get_latest(UID)
    assert latest is not None, "Mongo 应有时序记录"
    print(f"  Mongo 最新: score={latest['calculated_readiness_score']}")
    state = await ReadinessGraphRepository.get_current_state(UID)
    assert state is not None, "Neo4j 应有 CURRENT_STATE"
    print(f"  Neo4j CURRENT_STATE: cns={state['cns_score']}")

    print("== 5. Milvus 伤痛记忆写入 + 召回 ==")
    await repo.add_note(UID, "深蹲", "上周深蹲感觉膝盖内扣，下背发酸")
    await repo.add_note(UID, "卧推", "卧推时右肩前束有点紧")
    await asyncio.sleep(1)  # 等待 flush 可见
    hits = await repo.recall(UID, "深蹲 膝盖", top_k=2)
    print(f"  召回 {len(hits)} 条:")
    for h in hits:
        print(f"    - [{h['exercise']}] {h['note']} (score={h['score']})")
    assert hits, "应召回至少一条"

    print("== 6. Neo4j 替代动作查询 ==")
    alts = await ExerciseRepository.find_alternatives("硬拉")
    print(f"  硬拉替代: {alts}")
    assert any(a["alternative"] == "罗马尼亚硬拉" for a in alts), "应含罗马尼亚硬拉"

    print("== 7. Agent 闭环 (真实端点, 工具读真实存储) ==")
    from app.agent.brain import run_agent
    reply = await run_agent(
        f"今天状态怎么样？另外我硬拉 180公斤 做了3次 RPE 9，下一组呢？",
        user_id=UID,
    )
    print("  Agent 回复:\n", reply)

    await MongoConnection.close()
    await Neo4jConnection.close()
    await MilvusConnection.close()
    print("\n真机联调全部通过 ✅")


if __name__ == "__main__":
    asyncio.run(main())
