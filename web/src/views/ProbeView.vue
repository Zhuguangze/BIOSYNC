<script setup>
import { ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'
import { api } from '@/api/client'
import PageHeader from '@/components/PageHeader.vue'

const { userId } = storeToRefs(useUserStore())

// ── 探针 ──
const days = ref(7)
const probing = ref(false)
const probeRes = ref(null)
const probeErr = ref('')

async function runProbe() {
  probing.value = true
  probeErr.value = ''
  probeRes.value = null
  try {
    probeRes.value = await api.runProbe(userId.value, days.value)
  } catch (e) {
    probeErr.value = e.message
  } finally {
    probing.value = false
  }
}

// ── 伤痛/主观感受记忆 ──
const exercise = ref('')
const note = ref('')
const saving = ref(false)
const noteMsg = ref('')
const noteErr = ref('')

async function saveNote() {
  if (!exercise.value.trim() || !note.value.trim()) return
  saving.value = true
  noteMsg.value = ''
  noteErr.value = ''
  try {
    await api.addNote(userId.value, exercise.value.trim(), note.value.trim())
    noteMsg.value = `已沉淀到向量库：${exercise.value.trim()}`
    exercise.value = ''
    note.value = ''
  } catch (e) {
    noteErr.value = e.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div>
    <PageHeader title="探针 & 记忆" subtitle="状态采集 · 伤痛/主观感受沉淀 (RAG)" />

    <div class="cols">
      <section class="card">
        <div class="card-title">⚡ 数据探针</div>
        <p class="muted desc">从 Google Fit 拉取睡眠/心率 → 清洗插补 → 计算 Readiness → 写入三层记忆。</p>
        <label class="lbl">回溯天数</label>
        <div class="days-row">
          <input v-model.number="days" type="range" min="1" max="30" class="range" />
          <span class="days-val mono">{{ days }} 天</span>
        </div>
        <button class="btn btn-primary full" :disabled="probing" @click="runProbe">
          <span v-if="probing" class="spinner"></span>{{ probing ? '采集中…' : '运行探针' }}
        </button>

        <div v-if="probeErr" class="alert">{{ probeErr }}</div>
        <div v-if="probeRes" class="result">
          <div class="result-head">
            <span>Readiness</span>
            <span class="big mono">{{ Math.round(probeRes.readiness_score) }}</span>
          </div>
          <div class="kv"><span class="muted">数据质量</span><span class="q" :class="probeRes.quality">{{ probeRes.quality }}</span></div>
          <div class="kv"><span class="muted">总睡眠</span><span class="mono">{{ (probeRes.metrics.total_sleep_minutes / 60).toFixed(1) }} h</span></div>
          <div class="kv"><span class="muted">深睡占比</span><span class="mono">{{ Math.round(probeRes.metrics.deep_sleep_ratio * 100) }}%</span></div>
          <div class="kv"><span class="muted">静息心率</span><span class="mono">{{ probeRes.metrics.resting_heart_rate.toFixed(0) }} bpm</span></div>
          <div v-if="probeRes.imputed_fields?.length" class="kv">
            <span class="muted">插补字段</span><span class="mono">{{ probeRes.imputed_fields.join(', ') }}</span>
          </div>
        </div>
      </section>

      <section class="card">
        <div class="card-title">◈ 沉淀主观感受 / 伤痛记忆</div>
        <p class="muted desc">写入向量库供后续 RAG 检索，帮助 Agent 规避伤痛并给出个性化建议。</p>
        <label class="lbl">动作名称</label>
        <input v-model="exercise" class="field" placeholder="如：卧推 / 深蹲 / 硬拉" />
        <label class="lbl" style="margin-top: 14px">感受描述</label>
        <textarea v-model="note" class="field ta" rows="5" placeholder="如：卧推到第三组右肩前侧有轻微刺痛，降重后缓解…"></textarea>
        <button class="btn btn-primary full" :disabled="saving || !exercise.trim() || !note.trim()" @click="saveNote">
          <span v-if="saving" class="spinner"></span>{{ saving ? '写入中…' : '保存记忆' }}
        </button>
        <div v-if="noteErr" class="alert">{{ noteErr }}</div>
        <div v-if="noteMsg" class="notice">✓ {{ noteMsg }}</div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: start; }
.desc { font-size: 13px; margin-bottom: 18px; }
.full { width: 100%; justify-content: center; margin-top: 6px; }
.ta { resize: vertical; line-height: 1.6; }

.days-row { display: flex; align-items: center; gap: 14px; margin-bottom: 18px; }
.range { flex: 1; accent-color: var(--accent); }
.days-val { font-size: 14px; color: var(--accent); min-width: 46px; }

.result { margin-top: 18px; padding: 16px; background: rgba(7,11,20,0.4); border: 1px solid var(--border); border-radius: var(--radius-sm); }
.result-head { display: flex; align-items: center; justify-content: space-between; padding-bottom: 12px; margin-bottom: 12px; border-bottom: 1px solid var(--border); }
.big { font-size: 32px; font-weight: 800; color: var(--accent); }
.kv { display: flex; justify-content: space-between; padding: 6px 0; font-size: 14px; }
.q { text-transform: uppercase; font-size: 12px; padding: 2px 8px; border-radius: 999px; }
.q.raw { color: var(--good); background: rgba(46,230,201,0.1); }
.q.imputed { color: var(--warn); background: rgba(255,180,84,0.12); }
.q.fallback { color: var(--bad); background: rgba(255,92,122,0.12); }

.alert { background: rgba(255,92,122,0.1); border: 1px solid rgba(255,92,122,0.3); color: #ffb4c2; padding: 11px 14px; border-radius: var(--radius-sm); margin-top: 14px; font-size: 13.5px; }
.notice { background: rgba(46,230,201,0.1); border: 1px solid var(--border-hi); color: var(--accent); padding: 11px 14px; border-radius: var(--radius-sm); margin-top: 14px; font-size: 13.5px; }

@media (max-width: 820px) { .cols { grid-template-columns: 1fr; } }
</style>
