"""语义历史 RAG — 过往训练主观感受/伤痛记忆 (Milvus 向量检索层)。

将「上周练深蹲时感觉膝盖内扣且下背酸」这类自然语言主观记录向量化存储,
在安排相关动作前召回,生成风险提醒。

集合字段:
  id(auto) | user_id | exercise | note(原文) | embedding(向量)
"""
from __future__ import annotations

import asyncio

from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, utility

from app.core.logging import get_logger
from app.rag.embedder import EMBED_DIM, BaseEmbedder, get_embedder

logger = get_logger(__name__)

_COLLECTION = "injury_memory"
_ALIAS = "default"


class InjuryMemoryRepository:
    def __init__(self, embedder: BaseEmbedder | None = None):
        self._embedder = embedder or get_embedder()

    # ── 集合生命周期 ────────────────────────────────────────
    async def ensure_collection(self) -> None:
        """幂等建集合 + 向量索引。"""
        def _do() -> None:
            if utility.has_collection(_COLLECTION, using=_ALIAS):
                Collection(_COLLECTION, using=_ALIAS).load()
                return
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
                FieldSchema(name="user_id", dtype=DataType.VARCHAR, max_length=64),
                FieldSchema(name="exercise", dtype=DataType.VARCHAR, max_length=64),
                FieldSchema(name="note", dtype=DataType.VARCHAR, max_length=1024),
                FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=EMBED_DIM),
            ]
            schema = CollectionSchema(fields, description="训练主观感受/伤痛语义记忆")
            col = Collection(_COLLECTION, schema=schema, using=_ALIAS)
            col.create_index(
                field_name="embedding",
                index_params={
                    "metric_type": "COSINE",
                    "index_type": "IVF_FLAT",
                    "params": {"nlist": 128},
                },
            )
            col.load()
            logger.info("Milvus 集合 %s 已创建并加载", _COLLECTION)

        await asyncio.to_thread(_do)

    # ── 写入 ────────────────────────────────────────────────
    async def add_note(self, user_id: str, exercise: str, note: str) -> None:
        vec = await self._embedder.embed(f"{exercise} {note}")

        def _do() -> None:
            col = Collection(_COLLECTION, using=_ALIAS)
            col.insert([[user_id], [exercise], [note[:1024]], [vec]])
            col.flush()

        await asyncio.to_thread(_do)
        logger.info("写入伤痛记忆 user=%s exercise=%s", user_id, exercise)

    # ── 检索 ────────────────────────────────────────────────
    async def recall(self, user_id: str, query: str, top_k: int = 3) -> list[dict]:
        """按语义相似度召回该用户相关历史记录。"""
        vec = await self._embedder.embed(query)

        def _do() -> list[dict]:
            col = Collection(_COLLECTION, using=_ALIAS)
            results = col.search(
                data=[vec],
                anns_field="embedding",
                param={"metric_type": "COSINE", "params": {"nprobe": 16}},
                limit=top_k,
                expr=f'user_id == "{user_id}"',
                output_fields=["exercise", "note"],
            )
            hits: list[dict] = []
            for hit in results[0]:
                hits.append(
                    {
                        "exercise": hit.entity.get("exercise"),
                        "note": hit.entity.get("note"),
                        "score": round(float(hit.score), 4),
                    }
                )
            return hits

        return await asyncio.to_thread(_do)
