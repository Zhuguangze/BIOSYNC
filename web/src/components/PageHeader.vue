<script setup>
defineProps({ title: String, subtitle: String })
</script>

<template>
  <header class="page-head">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="subtitle" class="muted">{{ subtitle }}</p>
    </div>
    <div class="head-slot"><slot /></div>
  </header>
</template>

<style scoped>
.page-head {
  display: flex; align-items: flex-end; justify-content: space-between;
  gap: 20px; margin-bottom: 26px; flex-wrap: wrap;
}
h1 { font-size: 26px; font-weight: 700; letter-spacing: 0.01em; }
p { font-size: 14px; margin-top: 4px; }
.head-slot { display: flex; gap: 10px; align-items: center; }
</style>
