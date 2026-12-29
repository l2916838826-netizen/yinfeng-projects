<script setup lang="ts">
import { Plus, Minus } from 'lucide-vue-next'
defineProps<{ value: number; max: number }>()
const emit = defineEmits<{ change: [n: number] }>()
</script>
<template>
  <div class="stepper">
    <button type="button" aria-label="减少数量" :disabled="value <= 1" @click="emit('change', value - 1)">
      <Minus :size="15" />
    </button>
    <span>{{ value }}</span>
    <button
      type="button"
      aria-label="增加数量"
      :disabled="value >= Math.min(99, max)"
      @click="emit('change', value + 1)"
    >
      <Plus :size="15" />
    </button>
  </div>
</template>
