<script setup>
defineProps({
  icon: String,
  label: String,
  value: [String, Number],
  unit: String,
  hint: String,
  accent: { type: String, default: 'var(--accent)' },
})
</script>

<template>
  <div class="metric card">
    <div class="top">
      <span class="ic" :style="{ color: accent }">{{ icon }}</span>
      <span class="label">{{ label }}</span>
    </div>
    <div class="val mono">
      {{ value ?? '--' }}<span v-if="unit" class="u">{{ unit }}</span>
    </div>
    <div v-if="hint" class="hint muted">{{ hint }}</div>
  </div>
</template>

<style scoped>
.metric { padding: 18px 20px; display: flex; flex-direction: column; gap: 10px; }
.top { display: flex; align-items: center; gap: 9px; }
.ic { font-size: 17px; }
.label { font-size: 12px; color: var(--text-1); letter-spacing: 0.04em; }
.val { font-size: 30px; font-weight: 700; }
.u { font-size: 14px; color: var(--text-2); margin-left: 5px; font-weight: 500; }
.hint { font-size: 12px; }
</style>
