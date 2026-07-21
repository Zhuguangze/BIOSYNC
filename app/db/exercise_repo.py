"""动作图谱查询 — 替代动作 & 目标肌群 (供 Agent 工具调用)。"""
from __future__ import annotations

from app.core.logging import get_logger
from app.db.neo4j_client import Neo4jConnection

logger = get_logger(__name__)


class ExerciseRepository:
    @staticmethod
    async def find_alternatives(exercise: str) -> list[dict]:
        """查询某动作的替代动作及原因 (HAS_ALTERNATIVE)。"""
        driver = Neo4jConnection.driver()
        cypher = """
        MATCH (e:Exercise {name: $name})-[r:HAS_ALTERNATIVE]->(alt:Exercise)
        RETURN alt.name AS alternative, r.reason AS reason
        """
        async with driver.session() as session:
            result = await session.run(cypher, name=exercise)
            records = await result.data()
        return records

    @staticmethod
    async def target_muscles(exercise: str) -> list[str]:
        driver = Neo4jConnection.driver()
        cypher = """
        MATCH (e:Exercise {name: $name})-[:TARGETS]->(m:MuscleGroup)
        RETURN m.name AS muscle
        """
        async with driver.session() as session:
            result = await session.run(cypher, name=exercise)
            records = await result.data()
        return [r["muscle"] for r in records]
