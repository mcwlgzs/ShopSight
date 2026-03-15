import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const LS_KEY = 'shopsight_history'

export const useHistoryStore = defineStore('history', () => {
  const items = ref(JSON.parse(localStorage.getItem(LS_KEY) || '[]'))

  function save(entry) {
    const idx = items.value.findIndex(i => i.id === entry.id)
    if (idx >= 0) items.value[idx] = entry
    else items.value.unshift(entry)
    if (items.value.length > 50) items.value = items.value.slice(0, 50)
    localStorage.setItem(LS_KEY, JSON.stringify(items.value))
  }

  function clear() {
    items.value = []
    localStorage.removeItem(LS_KEY)
  }

  function find(taskId) {
    return items.value.find(i => i.id === taskId) || null
  }

  const count = computed(() => items.value.length)

  return { items, save, clear, find, count }
})
