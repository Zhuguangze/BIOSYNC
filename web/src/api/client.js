// 统一 API 客户端。所有请求走 /api 前缀，由 Vite 代理转发到 FastAPI :8000。
const BASE = '/api'

async function handle(res) {
  const text = await res.text()
  let data
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  if (!res.ok) {
    const detail = (data && data.detail) || res.statusText || '请求失败'
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return data
}

async function get(path) {
  return handle(await fetch(`${BASE}${path}`))
}

async function postJson(path, body) {
  return handle(
    await fetch(`${BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  )
}

async function postForm(path, formData) {
  return handle(await fetch(`${BASE}${path}`, { method: 'POST', body: formData }))
}

export const api = {
  // 健康检查
  health: () => get('/health'),
  deps: () => get('/health/deps'),
  // 探针
  runProbe: (userId, days = 7) => postJson(`/probe/run?user_id=${encodeURIComponent(userId)}&days=${days}`, {}),
  readiness: (userId) => get(`/probe/readiness/${encodeURIComponent(userId)}`),
  // Agent
  chat: (text, userId) => postJson('/agent/chat', { text, user_id: userId }),
  // 流式对话：SSE 逐 token 回调。onDelta(片段) / onDone() / onError(msg)
  chatStream: async (text, userId, { onDelta, onDone, onError, signal } = {}) => {
    let res
    try {
      res = await fetch(`${BASE}/agent/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, user_id: userId }),
        signal,
      })
    } catch (e) {
      onError?.(e.message)
      return
    }
    if (!res.ok || !res.body) {
      const t = await res.text().catch(() => '')
      onError?.(t || res.statusText || '流式请求失败')
      return
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buf = ''
    try {
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        buf += decoder.decode(value, { stream: true })
        // 按 SSE 事件分隔符切分
        const events = buf.split('\n\n')
        buf = events.pop() || ''
        for (const ev of events) {
          const line = ev.split('\n').find((l) => l.startsWith('data:'))
          if (!line) continue
          const payload = line.slice(5).trim()
          if (!payload) continue
          let obj
          try {
            obj = JSON.parse(payload)
          } catch {
            continue
          }
          if (obj.delta) onDelta?.(obj.delta)
          else if (obj.error) { onError?.(obj.error); return }
          else if (obj.done) { onDone?.(); return }
        }
      }
      onDone?.()
    } catch (e) {
      if (e.name !== 'AbortError') onError?.(e.message)
    }
  },
  voice: (audioFile, userId) => {
    const fd = new FormData()
    fd.append('audio', audioFile)
    fd.append('user_id', userId)
    return postForm('/agent/voice', fd)
  },
  addNote: (userId, exercise, note) => postJson('/agent/memory/note', { user_id: userId, exercise, note }),
  session: (userId) => get(`/agent/session/${encodeURIComponent(userId)}`),
  endSession: (userId) => postJson(`/agent/session/${encodeURIComponent(userId)}/end`, {}),
}
