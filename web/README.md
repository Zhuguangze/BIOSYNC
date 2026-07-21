# BioSync 前端 (体灵引擎)

Vue 3 + Vite + Pinia 单页应用，适配 BioSync FastAPI 后端。暗色生物科技风格，玻璃拟态 + 霓光设计。

## 页面

- **状态仪表盘** — Readiness 环形评分、睡眠/深睡/静息心率指标、Neo4j 图谱 CNS 状态、三层记忆连通性
- **Agent 对话** — 文字 / 语音 (音频上传) 训练决策闭环，含示例快捷输入
- **训练会话** — 当前会话组数 / 总容量 (tonnage)、分动作容量条形图、结束会话
- **探针 & 记忆** — 手动触发数据探针、沉淀主观感受/伤痛记忆到向量库 (RAG)

## 运行

```bash
cd web
npm install
npm run dev      # http://localhost:5173
```

先启动后端 (FastAPI 监听 `:8000`)。开发期请求走 `/api` 前缀，由 Vite 代理转发到后端，规避跨域 (后端未挂 CORS)。

若后端地址不同，改 [vite.config.js](vite.config.js) 中的 `proxy.target`。

## 构建

```bash
npm run build    # 产物在 dist/
npm run preview  # 本地预览产物
```

> 生产部署：将 `dist/` 交由 Nginx/CDN 托管，并把 `/api` 反代到后端；或直接由 FastAPI 挂载静态目录。生产环境后端需自行配置 CORS 或同源部署。

## 对接的接口

| 页面 | 接口 |
| --- | --- |
| 仪表盘 | `GET /health/deps` · `GET /probe/readiness/{user}` · `POST /probe/run` |
| 对话 | `POST /agent/chat` · `POST /agent/voice` |
| 会话 | `GET /agent/session/{user}` · `POST /agent/session/{user}/end` |
| 探针&记忆 | `POST /probe/run` · `POST /agent/memory/note` |

顶部侧栏可切换 `user_id` (持久化到 localStorage)，全站共用。
