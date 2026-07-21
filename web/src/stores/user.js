import { defineStore } from 'pinia'
import { ref } from 'vue'

// 全局当前用户 ID，持久化到 localStorage，各页面共用。
export const useUserStore = defineStore('user', () => {
  const userId = ref(localStorage.getItem('biosync_user') || 'athlete1')

  function setUser(id) {
    const v = (id || '').trim() || 'default'
    userId.value = v
    localStorage.setItem('biosync_user', v)
  }

  return { userId, setUser }
})
