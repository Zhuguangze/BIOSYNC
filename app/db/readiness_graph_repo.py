"""用户 Readiness 状态在 Neo4j 图谱中的写入/读取。

维护 (:User)-[:CURRENT_STATE]->(:Readiness) 关系。每次评估只保留一个
当前状态节点 (更新而非堆积),历史时序完整数据由 MongoDB 承担。
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.db.neo4j_client import Neo4jConnection

logger = get_logger(__name__)


class ReadinessGraphRepository:
    @staticmethod
    async def update_current_state(
        user_id: str,
        cns_score: float,
        resting_heart_rate: float,
        total_sleep_minutes: float,
    ) -> None:
        """更新用户当前 CNS 状态节点 (单一 CURRENT_STATE 关系)。"""
        driver = Neo4jConnection.driver()
        cypher = """
        MERGE (u:User {user_id: $user_id})
        // 断开旧的当前状态关系,保证只有一个 CURRENT_STATE
        WITH u
        OPTIONAL MATCH (u)-[old:CURRENT_STATE]->(:Readiness)
        DELETE old
        WITH u
        CREATE (r:Readiness {
            cns_score: $cns_score,
            resting_heart_rate: $rhr,
            total_sleep_minutes: $sleep,
            updated_at: datetime()
        })
        MERGE (u)-[:CURRENT_STATE]->(r)
        """
        async with driver.session() as session:
            await session.run(
                cypher,
                user_id=user_id,
                cns_score=cns_score,
                rhr=resting_heart_rate,
                sleep=total_sleep_minutes,
            )
        logger.info("Neo4j CURRENT_STATE 更新: user=%s cns=%.1f", user_id, cns_score)

    @staticmethod
    async def get_current_state(user_id: str) -> dict | None:
        driver = Neo4jConnection.driver()
        cypher = """
        MATCH (u:User {user_id: $user_id})-[:CURRENT_STATE]->(r:Readiness)
        RETURN r.cns_score AS cns_score,
               r.resting_heart_rate AS resting_heart_rate,
               r.total_sleep_minutes AS total_sleep_minutes,
               toString(r.updated_at) AS updated_at
        """
        async with driver.session() as session:
            result = await session.run(cypher, user_id=user_id)
            record = await result.single()
            return dict(record) if record else None
