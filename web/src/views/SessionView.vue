<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'
import { api } from '@/api/client'
import PageHeader from '@/components/PageHeader.vue'
import MetricCard from '@/components/MetricCard.vue'

const { userId } = storeToRefs(useUserStore())
const loading = ref(false)
const err = ref('')
const s = ref(null)
const ended = ref(null)

const active = computed(() => s.value?.active)
const perEx = computed(() => Object.entries(s.value?.per_exercise || {}).sort((a, b) => b[1] - a[1]))
const maxVol = computed(() => Math.max(1, ...perEx.value.map((e) => e[1])))

async function load() {
  loading.value = true
  err.value = ''
  ended.value = null
  try {
    s.value = await api.session(userId.value)
  } catch (e) {
    err.value = e.message
  } finally {
    loading.value = false
  }
}

async function endSession() {
  if (!confirm('结束当前训练会话并清空短期记忆？')) return
  loading.value = true
  err.value = ''
  try {
    const res = await api.endSession(userId.value)
    ended.value = res
    await load()
  } catch (e) {
    err.value = e.message
    loading.value = false
  }
}

onMounted(load)
watch(userId, load)
</script>

<template>
  <div>
    <PageHeader title="训练会话" subtitle="短期记忆 · 组数 / 总容量 (Tonnage)">
      <button class="btn btn-ghost" :disabled="loading" @click="load">↻ 刷新</button>
      <button class="btn" style="border-color: rgba(255,92,122,0.4); color: #ffb4c2"
        :disabled="loading || !active" @click="endSession">结束会话</button>
    </PageHeader>

    <div v-if="err" class="alert">{{ err }}</div>
    <div v-if="ended" class="notice">
      ✓ 会话已结束 — 共 {{ ended.set_count }} 组，总容量 {{ ended.total_volume }} kg
    </div>

    <div v-if="active" class="metrics">
      <MetricCard icon="⧗" label="已完成组数" :value="s.set_count" unit="组" accent="var(--accent-2)" />
      <MetricCard icon="Σ" label="总容量" :value="s.total_volume" unit="kg" hint="Σ 重量 × 次数" accent="var(--accent)" />
      <MetricCard icon="◈" label="涉及动作" :value="perEx.length" unit="个" accent="var(--accent-3)" />
    </div>

    <section v-if="active && perEx.length" class="card">
      <div class="card-title">◈ 分动作容量分布</div>
      <div class="bars">
        <div v-for="[name, vol] in perEx" :key="name" class="bar-row">
          <div class="bar-name">{{ name }}</div>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: (vol / maxVol) * 100 + '%' }"></div>
          </div>
          <div class="bar-val mono">{{ vol }} kg</div>
        </div>
      </div>
    </section>

    <section v-else-if="!loading" class="card empty">
      <div class="empty-icon">⧗</div>
      <div class="empty-title">当前无进行中的训练会话</div>
      <p class="muted">去 <RouterLink to="/chat" class="link">Agent 对话</RouterLink> 报一组训练即可开始，如「卧推 100 5次 RPE8」。</p>
    </section>
  </div>
</template>

<style scoped>
.metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 20px; }
.bars { display: flex; flex-direction: column; gap: 14px; }
.bar-row { display: grid; grid-template-columns: 140px 1fr 90px; align-items: center; gap: 14px; }
.bar-name { font-size: 14px; font-weight: 500; }
.bar-track { height: 12px; background: rgba(7,11,20,0.6); border-radius: 999px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); transition: width 0.8s cubic-bezier(0.22,1,0.36,1); box-shadow: 0 0 12px rgba(46,230,201,0.4); }
.bar-val { font-size: 13px; text-align: right; color: var(--text-1); }

.empty { text-align: center; padding: 56px 24px; }
.empty-icon { font-size: 44px; opacity: 0.35; margin-bottom: 14px; }
.empty-title { font-size: 17px; font-weight: 600; margin-bottom: 8px; }
.link { color: var(--accent); }

.alert { background: rgba(255,92,122,0.1); border: 1px solid rgba(255,92,122,0.3); color: #ffb4c2; padding: 12px 16px; border-radius: var(--radius-sm); margin-bottom: 18px; font-size: 14px; }
.notice { background: rgba(46,230,201,0.1); border: 1px solid var(--border-hi); color: var(--accent); padding: 12px 16px; border-radius: var(--radius-sm); margin-bottom: 18px; font-size: 14px; }

@media (max-width: 700px) { .metrics { grid-template-columns: 1fr; } .bar-row { grid-template-columns: 90px 1fr 70px; gap: 8px; } }
</style>
