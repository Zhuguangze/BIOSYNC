<script setup>
import { ref, nextTick } from 'vue'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'
import { api } from '@/api/client'
import PageHeader from '@/components/PageHeader.vue'

const { userId } = storeToRefs(useUserStore())

const messages = ref([
  { role: 'agent', text: '嗨，我是你的自调节训练助手。报一组训练给我，比如「卧推 100 5次 RPE8」，我会结合你的 CNS 恢复状态给出调整建议。', ts: Date.now() },
])
const input = ref('')
const sending = ref(false)
const scroller = ref(null)

const examples = ['卧推 100 5次 RPE8', '今天状态怎么样？', '深蹲下一组上多少合适', '肩膀有点不舒服']

async function scrollDown() {
  await nextTick()
  if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
}

async function send(text) {
  const content = (text ?? input.value).trim()
  if (!content || sending.value) return
  input.value = ''
  messages.value.push({ role: 'user', text: content, ts: Date.now() })
  scrollDown()
  sending.value = true

  // 预置一个流式占位气泡，逐 token 追加
  const bubble = { role: 'agent', text: '', ts: Date.now(), streaming: true }
  messages.value.push(bubble)

  await api.chatStream(content, userId.value, {
    onDelta: (delta) => {
      bubble.text += delta
      scrollDown()
    },
    onDone: () => {
      bubble.streaming = false
      if (!bubble.text) bubble.text = '(空回复)'
      sending.value = false
      scrollDown()
    },
    onError: (msg) => {
      // 移除空占位，改为错误气泡
      const idx = messages.value.indexOf(bubble)
      if (idx !== -1 && !bubble.text) messages.value.splice(idx, 1)
      else bubble.streaming = false
      messages.value.push({ role: 'error', text: msg, ts: Date.now() })
      sending.value = false
      scrollDown()
    },
  })
}

// 语音：上传音频 -> 转写 -> 决策
const uploading = ref(false)
const fileInput = ref(null)
function pickFile() { fileInput.value?.click() }
async function onFile(e) {
  const f = e.target.files?.[0]
  if (!f) return
  uploading.value = true
  messages.value.push({ role: 'user', text: `🎙 语音：${f.name}`, ts: Date.now() })
  scrollDown()
  try {
    const res = await api.voice(f, userId.value)
    if (res.transcript) messages.value.push({ role: 'transcript', text: res.transcript, ts: Date.now() })
    messages.value.push({ role: 'agent', text: res.reply || '(空回复)', ts: Date.now() })
  } catch (err) {
    messages.value.push({ role: 'error', text: err.message, ts: Date.now() })
  } finally {
    uploading.value = false
    e.target.value = ''
    scrollDown()
  }
}

function time(ts) { return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }
</script>

<template>
  <div class="chat-page">
    <PageHeader title="Agent 对话" subtitle="自然语言训练闭环 · 文字 / 语音 → 决策" />

    <div class="chat-card card">
      <div ref="scroller" class="stream">
        <div v-for="(m, i) in messages" :key="i" class="row" :class="m.role">
          <div v-if="m.role === 'agent'" class="avatar">⚡</div>
          <div class="bubble">
            <div v-if="m.role === 'transcript'" class="tag">转写</div>
            <div v-if="m.role === 'error'" class="tag err">错误</div>
            <div class="text">{{ m.text }}<span v-if="m.streaming" class="cursor"></span></div>
            <div v-if="!m.streaming" class="ts">{{ time(m.ts) }}</div>
          </div>
        </div>
        <div v-if="uploading" class="row agent">
          <div class="avatar">⚡</div>
          <div class="bubble typing"><span></span><span></span><span></span></div>
        </div>
      </div>

      <div class="examples">
        <button v-for="ex in examples" :key="ex" class="chip" :disabled="sending" @click="send(ex)">{{ ex }}</button>
      </div>

      <div class="composer">
        <button class="btn btn-ghost mic" :disabled="uploading || sending" title="上传语音" @click="pickFile">
          <span v-if="uploading" class="spinner"></span><span v-else>🎙</span>
        </button>
        <input ref="fileInput" type="file" accept="audio/*" hidden @change="onFile" />
        <input
          v-model="input" class="field msg-input"
          placeholder="报一组训练，或问我任何训练问题…"
          :disabled="sending" @keyup.enter="send()"
        />
        <button class="btn btn-primary" :disabled="sending || !input.trim()" @click="send()">发送 ↵</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-page { display: flex; flex-direction: column; height: calc(100vh - 68px); }
.chat-card { flex: 1; display: flex; flex-direction: column; padding: 0; overflow: hidden; }

.stream { flex: 1; overflow-y: auto; padding: 24px; display: flex; flex-direction: column; gap: 16px; }
.row { display: flex; gap: 10px; max-width: 78%; }
.row.user { align-self: flex-end; flex-direction: row-reverse; }
.row.error, .row.transcript { align-self: center; max-width: 88%; }

.avatar {
  width: 34px; height: 34px; border-radius: 10px; flex-shrink: 0;
  display: grid; place-items: center; font-size: 16px;
  background: linear-gradient(135deg, var(--accent), var(--accent-2));
  box-shadow: var(--glow);
}
.bubble {
  background: var(--surface-solid); border: 1px solid var(--border);
  border-radius: 14px; padding: 11px 15px; font-size: 14.5px;
}
.row.user .bubble { background: linear-gradient(135deg, rgba(46,230,201,0.16), rgba(109,139,255,0.16)); border-color: var(--border-hi); }
.row.transcript .bubble { background: rgba(109,139,255,0.08); border-style: dashed; }
.row.error .bubble { background: rgba(255,92,122,0.1); border-color: rgba(255,92,122,0.3); color: #ffb4c2; }
.text { white-space: pre-wrap; word-break: break-word; line-height: 1.6; }
.ts { font-size: 10px; color: var(--text-2); margin-top: 5px; text-align: right; }
.tag { font-size: 10px; letter-spacing: 0.1em; color: var(--accent-2); margin-bottom: 4px; text-transform: uppercase; }
.tag.err { color: var(--bad); }

.cursor {
  display: inline-block; width: 7px; height: 1.05em; margin-left: 3px;
  vertical-align: text-bottom; background: var(--accent);
  border-radius: 1px; animation: blink 1s step-start infinite;
}
@keyframes blink { 50% { opacity: 0; } }

.typing { display: flex; gap: 5px; align-items: center; padding: 15px; }
.typing span { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); animation: pulse 1s infinite; }
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }

.examples { display: flex; gap: 8px; padding: 0 20px 12px; flex-wrap: wrap; }
.chip {
  font-size: 12.5px; padding: 6px 12px; border-radius: 999px;
  background: rgba(120,160,220,0.06); border: 1px solid var(--border); color: var(--text-1);
  transition: all 0.16s;
}
.chip:hover:not(:disabled) { border-color: var(--border-hi); color: var(--text-0); }

.composer { display: flex; gap: 10px; padding: 16px 20px; border-top: 1px solid var(--border); background: rgba(7,11,20,0.4); }
.mic { padding: 10px 14px; }
.msg-input { flex: 1; }

@media (max-width: 820px) { .chat-page { height: auto; min-height: 70vh; } .row { max-width: 92%; } }
</style>
