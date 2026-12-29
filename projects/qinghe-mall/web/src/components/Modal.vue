<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, nextTick } from 'vue'
import { X } from 'lucide-vue-next'
defineProps<{ title: string; side?: boolean; wide?: boolean; quiet?: boolean; custom?: string }>()
const emit = defineEmits<{ close: [] }>()
const box = ref<HTMLElement>()
let previous: HTMLElement | null
function press(e: KeyboardEvent) {
  const dialogs = document.querySelectorAll<HTMLElement>('.overlay')
  if (box.value?.parentElement !== dialogs[dialogs.length - 1]) return
  if (e.key === 'Escape') {
    e.preventDefault()
    emit('close')
  }
  if (e.key === 'Tab' && box.value) {
    const fields = [
      ...box.value.querySelectorAll<HTMLElement>(
        'a[href],button:not([disabled]),input:not([disabled]),textarea,select,[tabindex="0"]'
      ),
    ].filter((x) => x.offsetParent !== null)
    if (!fields.length) return e.preventDefault()
    if (e.shiftKey && (document.activeElement === fields[0] || document.activeElement === box.value)) {
      e.preventDefault()
      fields.at(-1)?.focus()
    } else if (!e.shiftKey && document.activeElement === fields.at(-1)) {
      e.preventDefault()
      fields[0].focus()
    }
  }
}
onMounted(async () => {
  previous = document.activeElement as HTMLElement
  document.body.classList.add('locked')
  document.addEventListener('keydown', press)
  await nextTick()
  const first = box.value?.querySelector<HTMLElement>('[data-focus]')
  ;(first || box.value)?.focus({ preventScroll: true })
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', press)
  if (document.querySelectorAll('.overlay').length <= 1) document.body.classList.remove('locked')
  previous?.focus({ preventScroll: true })
})
</script>
<template>
  <Teleport to="body">
    <div class="overlay" :class="{ side }" @mousedown.self="emit('close')">
      <section
        ref="box"
        tabindex="-1"
        class="modal"
        :class="[{ wide }, custom]"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <div class="modal-head" :class="{ quiet }">
          <h2 v-if="!quiet">{{ title }}</h2>
          <button type="button" class="icon close" aria-label="关闭" @click="emit('close')">
            <X :size="21" />
          </button>
        </div>
        <slot />
      </section>
    </div>
  </Teleport>
</template>
