<script setup>
import { computed } from 'vue'

const props = defineProps({
  score: { type: Number, default: null },
  size: { type: Number, default: 200 },
})

const R = 82
const CIRC = 2 * Math.PI * R

const pct = computed(() => (props.score == null ? 0 : Math.max(0, Math.min(100, props.score))))
const dash = computed(() => `${(pct.value / 100) * CIRC} ${CIRC}`)

// 分档：低恢复(红) / 一般(黄) / 良好(青)
const tier = computed(() => {
  if (props.score == null) return { label: '暂无数据', color: 'var(--text-2)' }
  if (props.score >= 70) return { label: '恢复良好', color: 'var(--good)' }
  if (props.score >= 45) return { label: '中等恢复', color: 'var(--warn)' }
  return { label: '恢复不足', color: 'var(--bad)' }
})
</script>

<template>
  <div class="gauge" :style="{ width: size + 'px', height: size + 'px' }">
    <svg viewBox="0 0 200 200">
      <defs>
        <linearGradient id="gaugeGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="var(--accent)" />
          <stop offset="100%" stop-color="var(--accent-2)" />
        </linearGradient>
      </defs>
      <circle cx="100" cy="100" :r="R" fill="none" stroke="rgba(120,160,220,0.12)" stroke-width="14" />
      <circle
        cx="100" cy="100" :r="R" fill="none"
        :stroke="score >= 45 || score == null ? 'url(#gaugeGrad)' : 'var(--bad)'"
        stroke-width="14" stroke-linecap="round"
        :stroke-dasharray="dash"
        transform="rotate(-90 100 100)"
        class="arc"
      />
    </svg>
    <div class="center">
      <div class="score mono" :style="{ color: tier.color }">{{ score == null ? '--' : Math.round(score) }}</div>
      <div class="unit">Readiness</div>
      <div class="tier" :style="{ color: tier.color }">{{ tier.label }}</div>
    </div>
  </div>
</template>

<style scoped>
.gauge { position: relative; display: grid; place-items: center; }
svg { width: 100%; height: 100%; }
.arc { transition: stroke-dasharray 0.9s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 6px rgba(46,230,201,0.4)); }
.center { position: absolute; text-align: center; }
.score { font-size: 52px; font-weight: 800; line-height: 1; }
.unit { font-size: 11px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--text-2); margin-top: 6px; }
.tier { font-size: 13px; font-weight: 600; margin-top: 8px; }
</style>
