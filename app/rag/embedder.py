"""Embedding 抽象层。

生产环境接入真实 embedding 模型 (如 voyage/openai);为保证在无外部
密钥时管道仍可端到端跑通与测试,提供一个确定性的本地哈希 embedder 兜底。
两者维度保持一致,便于 Milvus 集合 schema 固定。
"""
from __future__ import annotations

import hashlib
import math

from app.core.logging import get_logger

logger = get_logger(__name__)

EMBED_DIM = 384


class BaseEmbedder:
    dim: int = EMBED_DIM

    async def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class HashEmbedder(BaseEmbedder):
    """确定性本地 embedder — 无需外部服务。

    基于字符 n-gram 的哈希桶 + L2 归一化。语义质量有限,仅用于打通
    RAG 链路与离线测试;相同文本恒定向量,便于断言。
    """

    def __init__(self, dim: int = EMBED_DIM):
        self.dim = dim

    async def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = text.lower().split()
        # 词 + 2-gram 一起入桶,提升区分度
        grams = list(tokens)
        for i in range(len(tokens) - 1):
            grams.append(tokens[i] + tokens[i + 1])
        for g in grams:
            h = int(hashlib.md5(g.encode("utf-8")).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


def get_embedder() -> BaseEmbedder:
    """工厂: 后续可依据配置切换真实模型。当前返回本地兜底 embedder。"""
    return HashEmbedder()
