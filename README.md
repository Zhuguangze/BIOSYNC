# BioSync (体灵引擎)

面向硬核健身爱好者的「自调节 (Auto-Regulation)」多模态 AI 智能体。接入华为 Watch GT5 睡眠/HRV 时序数据评估中枢神经 (CNS) 恢复状态,结合组间 RPE 通过规则引擎实时调整训练容量与强度。

## 架构

**三层混合记忆:**
- **原始时序层 (MongoDB):** 手表同步的睡眠/心率高频时序数据及原始训练日志
- **向量检索层 (Milvus):** 运动解剖学知识 & 历史主观感受 Embeddings (RAG)
- **知识图谱层 (Neo4j):** 四层图谱 — 用户状态 / 解剖学部位 / 动作模式 / 替代动作

**技术栈:** Python 3.11+ · asyncio/httpx · FastAPI · LangGraph 编排 · 全量 Docker 化

## 目录结构

```
BioSync/
├── docker-compose.yml     # 一键编排 MongoDB / Neo4j / Milvus(+etcd/minio) / api
├── Dockerfile             # FastAPI 应用镜像
├── requirements.txt
├── .env.example
└── app/
    ├── main.py            # FastAPI 入口 + lifespan 连接管理
    ├── core/
    │   ├── config.py      # pydantic-settings 集中配置
    │   └── logging.py
    ├── db/
    │   ├── mongo.py       # 原始时序层客户端
    │   ├── neo4j_client.py# 知识图谱层客户端
    │   └── milvus_client.py# 向量检索层客户端
    └── api/
        └── health.py      # 健康检查 (含依赖就绪探针)
```

## 快速开始

```bash
# 1. 准备环境变量
cp .env.example .env

# 2. 一键拉起全部基础设施 + API
docker compose up -d --build

# 3. 验证
curl http://localhost:8000/health        # 存活
curl http://localhost:8000/health/deps   # 三层存储连通性
```

管理面板: Neo4j Browser `http://localhost:7474` · MinIO `http://localhost:9001`

## 交互方式

**命令行闭环** (语音/文字 -> 决策 -> 文字):
```bash
python -m app.cli --user athlete1
# 文字: 直接说训练情况,如 "卧推 100 5次 RPE8"
# 语音: :voice path/to/audio.wav
# :session 查看累计  ·  :end 结束会话  ·  :quit 退出
```

**HTTP API:**
- `POST /agent/chat` — 文字对话 `{text, user_id}`
- `POST /agent/voice` — 语音交互 (multipart: audio 文件 + user_id)
- `POST /agent/memory/note` — 沉淀主观感受到向量库
- `GET /agent/session/{user_id}` · `POST /agent/session/{user_id}/end` — 会话汇总/结束
- `POST /probe/run` · `GET /probe/readiness/{user_id}` — 数据探针

> LLM 走 OpenAI 兼容端点 (LiteLLM 代理),在 `.env` 配 `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY`;
> 留空 `LLM_BASE_URL` 则回退原生 provider。

## 开发路线

- [x] **Phase 1** — 基础设施构建 (Docker 编排 + FastAPI 骨架)
- [x] **Phase 2** — 状态探针与图谱写入 (Google Fit 异步拉取 + 插补 + Readiness 计算 + MongoDB/Neo4j 写入)
- [x] **Phase 3** — 核心调重与 RAG 引擎 (e1RM 规则引擎 + Milvus 伤痛记忆 RAG + LangGraph v1 Function Calling Agent)
- [x] **Phase 4** — 多模态交互层 (faster-whisper STT + 短期会话记忆 + 语音/文字决策闭环)
