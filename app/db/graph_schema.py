"""Neo4j 四层知识图谱初始化与 Readiness 状态写入。

四层拓扑:
  1. 用户状态层: (:User)-[:CURRENT_STATE]->(:Readiness {cns_score})
  2. 解剖学部位层: (:MuscleGroup {name})
  3. 动作模式层: (:Exercise)-[:TARGETS]->(:MuscleGroup)
  4. 替代动作层: (:Exercise)-[:HAS_ALTERNATIVE {reason}]->(:Exercise)

初始化脚本幂等 (MERGE),可重复执行。种子数据覆盖常见复合动作,
供 Phase 3 的替代动作查询使用。
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.db.neo4j_client import Neo4jConnection

logger = get_logger(__name__)

# 约束: 保证核心节点唯一性
_CONSTRAINTS = [
    "CREATE CONSTRAINT user_id IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE",
    "CREATE CONSTRAINT muscle_name IF NOT EXISTS FOR (m:MuscleGroup) REQUIRE m.name IS UNIQUE",
    "CREATE CONSTRAINT exercise_name IF NOT EXISTS FOR (e:Exercise) REQUIRE e.name IS UNIQUE",
]

# 种子: 肌群
_MUSCLE_GROUPS = ["胸", "背", "腿", "肩", "手臂", "核心", "臀"]

# 种子: 动作 -> 目标肌群 (TARGETS)
_EXERCISES = [
    ("卧推", "胸"),
    ("上斜卧推", "胸"),
    ("深蹲", "腿"),
    ("硬拉", "背"),
    ("罗马尼亚硬拉", "腿"),
    ("引体向上", "背"),
    ("杠铃划船", "背"),
    ("过头推举", "肩"),
    ("腿举", "腿"),
    ("臀桥", "臀"),
]

# 种子: 替代动作 (HAS_ALTERNATIVE) — reason 标注降 CNS 负荷等原因
_ALTERNATIVES = [
    ("硬拉", "罗马尼亚硬拉", "lower_cns_taxing"),
    ("深蹲", "腿举", "lower_cns_taxing"),
    ("卧推", "上斜卧推", "similar_pattern"),
    ("引体向上", "杠铃划船", "similar_pattern"),
]


async def init_graph_schema() -> None:
    """建立约束并写入种子拓扑 (幂等)。"""
    driver = Neo4jConnection.driver()
    async with driver.session() as session:
        for cypher in _CONSTRAINTS:
            await session.run(cypher)

        await session.run(
            "UNWIND $names AS n MERGE (:MuscleGroup {name: n})",
            names=_MUSCLE_GROUPS,
        )
        await session.run(
            """
            UNWIND $rows AS row
            MERGE (e:Exercise {name: row[0]})
            MERGE (m:MuscleGroup {name: row[1]})
            MERGE (e)-[:TARGETS]->(m)
            """,
            rows=[list(r) for r in _EXERCISES],
        )
        await session.run(
            """
            UNWIND $rows AS row
            MERGE (a:Exercise {name: row[0]})
            MERGE (b:Exercise {name: row[1]})
            MERGE (a)-[r:HAS_ALTERNATIVE]->(b)
            SET r.reason = row[2]
            """,
            rows=[list(r) for r in _ALTERNATIVES],
        )
    logger.info(
        "Neo4j 图谱初始化完成: %d 肌群 / %d 动作 / %d 替代关系",
        len(_MUSCLE_GROUPS), len(_EXERCISES), len(_ALTERNATIVES),
    )
