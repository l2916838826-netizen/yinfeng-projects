<script setup lang="ts">
import { ShoppingBasket } from 'lucide-vue-next'
defineProps<{ title: string; hint?: string }>()
</script>
<template>
  <div class="empty">
    <span class="empty-mark"
      ><slot name="icon"><ShoppingBasket :size="36" :stroke-width="1.6" /></slot
    ></span>
    <h3>{{ title }}</h3>
    <p v-if="hint">{{ hint }}</p>
    <slot />
  </div>
</template>
