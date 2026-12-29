<script setup lang="ts">
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
defineProps<{ total: number; size: number; page: number }>()
const emit = defineEmits<{ go: [n: number] }>()
</script>
<template>
  <div v-if="total > size" class="pager">
    <span>共 {{ total }} 条</span>
    <button class="icon" :disabled="page <= 1" aria-label="上一页" @click="emit('go', page - 1)">
      <ChevronLeft :size="18" />
    </button>
    <b>{{ page }} / {{ Math.ceil(total / size) }}</b>
    <button class="icon" :disabled="page * size >= total" aria-label="下一页" @click="emit('go', page + 1)">
      <ChevronRight :size="18" />
    </button>
  </div>
</template>
