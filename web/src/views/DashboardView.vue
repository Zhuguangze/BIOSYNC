<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'
import { api } from '@/api/client'
import PageHeader from '@/components/PageHeader.vue'
import ReadinessGauge from '@/components/ReadinessGauge.vue'
import MetricCard from '@/components/MetricCard.vue'

const { userId } = storeToRefs(useUserStore())

const loading = ref(false)
const err = ref('')
const data = ref(null)   // /probe/readiness 返回
const deps = ref(null)   // /health/deps 返回

const score = computed(() => {
  const s = data.value?.current_state?.cns_score
  const l = data.value?.latest_record?.readiness_score
  return s ?? l ?? null
})
const metrics = computed(() => data.value?.latest_record?.metrics || null)
const cur = computed(() => data.value?.current_state || null)
const updatedAt = computed(() => {
  const t = cur.value?.updated_at || data.value?.latest_record?.timestamp
  if (!t) return null
  try { return new Date(t).toLocaleString('zh-CN') } catch { return t }
})

function sleepH(min) { return min == null ? null : (min / 60).toFixed(1) }
function pct(r) { return r == null ? null : Math.round(r * 100) }

async function load() {
  loading.value = true
  err.value = ''
  try {
    const [r, d] = await Promise.allSettled([api.readiness(userId.value), api.deps()])
    data.value = r.status === 'fulfilled' ? r.value : null
    deps.value = d.status === 'fulfilled' ? d.value : null
    if (r.status === 'rejected') err.value = r.reason.message
  } finally {
    loading.value = false
  }
}

async function runProbe() {
  loading.value = true
  err.value = ''
  try {
    await api.runProbe(userId.value)
    await load()
  } catch (e) {
    err.value = e.message
    loading.value = false
  }
}

onMounted(load)
watch(userId, load)

const depList = computed(() => {
  const d = deps.value?.dependencies || {}
  return [
    { key: 'MongoDB', v: d.mongodb, desc: '原始时序层' },
    { key: 'Neo4j', v: d.neo4j, desc: '知识图谱层' },
    { key: 'Milvus', v: d.milvus, desc: '向量检索层' },
  ]
})
</script>

<template>
  <div>
    <PageHeader title="状态仪表盘" subtitle="中枢神经 (CNS) 恢复评估 · 三层混合记忆">
      <button class="btn btn-ghost" :disabled="loading" @click="load">
        <span v-if="loading" class="spinner"></span><span v-else>↻</span> 刷新
      </button>
      <button class="btn btn-primary" :disabled="loading" @click="runProbe">⚡ 运行探针</button>
    </PageHeader>

    <div v-if="err" class="alert">{{ err }}</div>

    <div class="grid">
      <section class="card gauge-card">
        <div class="card-title">◎ Readiness 评分</div>
        <div class="gauge-wrap">
          <ReadinessGauge :score="score" />
        </div>
        <div class="upd muted" v-if="updatedAt">更新于 {{ updatedAt }}</div>
        <div class="upd muted" v-else>暂无评估记录，运行探针生成</div>
      </section>

      <div class="metrics">
        <MetricCard icon="☾" label="总睡眠" :value="sleepH(metrics?.total_sleep_minutes)" unit="h"
          :hint="metrics ? '目标 7-9 小时' : '待探针采集'" accent="var(--accent-2)" />
        <MetricCard icon="⌁" label="深睡占比" :value="pct(metrics?.deep_sleep_ratio)" unit="%"
          :hint="metrics ? '理想 15-25%' : '待探针采集'" accent="var(--accent)" />
        <MetricCard icon="♥" label="静息心率" :value="metrics?.resting_heart_rate?.toFixed?.(0)" unit="bpm"
          :hint="metrics ? '越低通常越好' : '待探针采集'" accent="var(--accent-3)" />
        <MetricCard icon="⧗" label="图谱 CNS" :value="cur?.cns_score?.toFixed?.(0)" unit=""
          :hint="cur ? 'Neo4j 当前状态' : '暂无图谱状态'" accent="var(--accent)" />
      </div>

      <section class="card deps-card">
        <div class="card-title">⚙ 三层记忆连通性</div>
        <div class="deps">
          <div v-for="d in depList" :key="d.key" class="dep">
            <span class="dot" :class="{ up: d.v === 'up', down: d.v === 'down' }"></span>
            <div class="dep-info">
              <div class="dep-name">{{ d.key }}</div>
              <div class="dep-desc muted">{{ d.desc }}</div>
            </div>
            <span class="dep-state" :class="d.v">{{ d.v === 'up' ? '在线' : d.v === 'down' ? '离线' : '未知' }}</span>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.grid { display: grid; grid-template-columns: 340px 1fr; gap: 20px; align-items: start; }
.gauge-card { grid-row: span 2; display: flex; flex-direction: column; align-items: center; }
.gauge-card .card-title { align-self: flex-start; }
.gauge-wrap { padding: 16px 0 10px; }
.upd { font-size: 12px; text-align: center; }

.metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.deps-card { grid-column: 2; }
.deps { display: flex; flex-direction: column; gap: 8px; }
.dep {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 14px; border-radius: var(--radius-sm);
  background: rgba(7, 11, 20, 0.4); border: 1px solid var(--border);
}
.dep-info { flex: 1; }
.dep-name { font-size: 14px; font-weight: 600; }
.dep-desc { font-size: 12px; }
.dep-state { font-size: 12px; padding: 3px 10px; border-radius: 999px; }
.dep-state.up { color: var(--good); background: rgba(46, 230, 201, 0.1); }
.dep-state.down { color: var(--bad); background: rgba(255, 92, 122, 0.1); }

.alert {
  background: rgba(255, 92, 122, 0.1); border: 1px solid rgba(255, 92, 122, 0.3);
  color: #ffb4c2; padding: 12px 16px; border-radius: var(--radius-sm); margin-bottom: 18px; font-size: 14px;
}

@media (max-width: 900px) {
  .grid { grid-template-columns: 1fr; }
  .gauge-card { grid-row: auto; }
  .deps-card { grid-column: auto; }
}
</style>
