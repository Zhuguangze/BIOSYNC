<script setup>
import { ref, onMounted } from 'vue'
import { useUserStore } from '@/stores/user'
import { api } from '@/api/client'

const userStore = useUserStore()
const editing = ref(false)
const draft = ref(userStore.userId)
const online = ref(null) // null=未知, true/false

const nav = [
  { to: '/dashboard', label: '状态仪表盘', icon: '◎' },
  { to: '/chat', label: 'Agent 对话', icon: '✦' },
  { to: '/session', label: '训练会话', icon: '⧗' },
  { to: '/probe', label: '探针 & 记忆', icon: '⚡' },
]

async function ping() {
  try {
    await api.health()
    online.value = true
  } catch {
    online.value = false
  }
}

function saveUser() {
  userStore.setUser(draft.value)
  draft.value = userStore.userId
  editing.value = false
}

onMounted(() => {
  ping()
  setInterval(ping, 15000)
})
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">⚡</div>
        <div>
          <div class="brand-name">BioSync</div>
          <div class="brand-sub">体灵引擎</div>
        </div>
      </div>

      <nav class="nav">
        <RouterLink v-for="n in nav" :key="n.to" :to="n.to" class="nav-item" active-class="active">
          <span class="nav-icon">{{ n.icon }}</span>
          <span>{{ n.label }}</span>
        </RouterLink>
      </nav>

      <div class="side-foot">
        <div class="user-box">
          <div class="lbl">当前用户</div>
          <div v-if="!editing" class="user-row" @click="editing = true">
            <span class="user-id mono">{{ userStore.userId }}</span>
            <span class="edit-hint">编辑</span>
          </div>
          <div v-else class="user-edit">
            <input v-model="draft" class="field" @keyup.enter="saveUser" />
            <button class="btn btn-primary" @click="saveUser">✓</button>
          </div>
        </div>
        <div class="conn">
          <span class="dot" :class="{ up: online === true, down: online === false }"></span>
          <span class="muted">{{ online === null ? '检测中' : online ? '后端在线' : '后端离线' }}</span>
        </div>
      </div>
    </aside>

    <main class="content">
      <RouterView v-slot="{ Component }">
        <Transition name="fade" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
  </div>
</template>

<style scoped>
.shell { display: flex; min-height: 100vh; }

.sidebar {
  width: 248px;
  flex-shrink: 0;
  padding: 26px 18px;
  display: flex;
  flex-direction: column;
  gap: 28px;
  border-right: 1px solid var(--border);
  background: rgba(9, 14, 25, 0.6);
  backdrop-filter: blur(12px);
  position: sticky;
  top: 0;
  height: 100vh;
}

.brand { display: flex; align-items: center; gap: 12px; padding: 4px 6px; }
.brand-mark {
  width: 42px; height: 42px; border-radius: 12px;
  display: grid; place-items: center; font-size: 22px;
  background: linear-gradient(135deg, var(--accent), var(--accent-2));
  box-shadow: var(--glow);
}
.brand-name { font-size: 18px; font-weight: 700; letter-spacing: 0.02em; }
.brand-sub { font-size: 11px; color: var(--text-2); letter-spacing: 0.28em; }

.nav { display: flex; flex-direction: column; gap: 4px; flex: 1; }
.nav-item {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 14px; border-radius: var(--radius-sm);
  color: var(--text-1); font-size: 14px; font-weight: 500;
  border: 1px solid transparent;
  transition: all 0.16s ease;
}
.nav-item:hover { background: rgba(120, 160, 220, 0.07); color: var(--text-0); }
.nav-item.active {
  background: rgba(46, 230, 201, 0.1);
  border-color: var(--border-hi);
  color: var(--text-0);
}
.nav-item.active .nav-icon { color: var(--accent); text-shadow: 0 0 10px var(--accent); }
.nav-icon { width: 20px; text-align: center; font-size: 15px; }

.side-foot { display: flex; flex-direction: column; gap: 14px; }
.user-box { background: rgba(7, 11, 20, 0.5); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 12px; }
.user-row { display: flex; align-items: center; justify-content: space-between; cursor: pointer; }
.user-id { font-size: 15px; font-weight: 600; color: var(--accent); }
.edit-hint { font-size: 11px; color: var(--text-2); }
.user-row:hover .edit-hint { color: var(--text-1); }
.user-edit { display: flex; gap: 6px; }
.user-edit .field { padding: 7px 10px; }
.user-edit .btn { padding: 7px 12px; }
.conn { display: flex; align-items: center; gap: 8px; font-size: 12px; padding: 0 4px; }

.content { flex: 1; padding: 34px 40px; max-width: 1240px; width: 100%; }

@media (max-width: 820px) {
  .shell { flex-direction: column; }
  .sidebar { width: 100%; height: auto; position: relative; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 16px; }
  .nav { flex-direction: row; flex-wrap: wrap; }
  .content { padding: 22px 18px; }
}
</style>
