<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, ChevronLeft, ChevronRight, Sun } from 'lucide-vue-next'
import { catalog, viewing } from '../store'
import { brief } from '../http'
const offers = [
  { image: 'orange', name: '赣南脐橙', tag: '时令水果', phrase: '正当季', text: '果肉饱满，清甜多汁' },
  { image: 'berry', name: '丹东红颜草莓', tag: '产地水果', phrase: '', text: '细嫩多汁，满口草莓香' },
  { image: 'bread', name: '法式黄油可颂', tag: '早餐推荐', phrase: '', text: '层层起酥，浓郁黄油香' },
]
const slides = computed(() =>
  offers
    .map((s) => {
      const product = catalog.value.products.find((p) => p.name === s.name && p.stock > 0)
      return product ? { ...s, product } : null
    })
    .filter((s) => s !== null)
)
const index = ref(0)
const current = computed(() => slides.value[index.value % slides.value.length])
function turn(n: number) {
  index.value = (index.value + n + slides.value.length) % slides.value.length
}
let startX = 0
function swipe(e: TouchEvent) {
  const dx = e.changedTouches[0].clientX - startX
  if (Math.abs(dx) > 45) turn(dx > 0 ? -1 : 1)
}
</script>
<template>
  <section
    v-if="current"
    class="banner"
    :class="current.image"
    aria-label="精选商品轮播"
    @keydown.left="turn(-1)"
    @keydown.right="turn(1)"
    @touchstart.passive="startX = $event.touches[0].clientX"
    @touchend.passive="swipe"
  >
    <Transition name="fade">
      <picture :key="current.image" class="banner-photo">
        <source media="(max-width: 700px)" :srcset="'/images/' + current.image + '-sm.webp'" />
        <img :src="'/images/' + current.image + '.webp'" :alt="current.name" fetchpriority="high" />
      </picture>
    </Transition>
    <div class="banner-copy" :key="current.name" aria-live="polite">
      <div class="banner-label"><Sun :size="18" :stroke-width="2.3" />{{ current.tag }}</div>
      <h1 class="ts-title">
        {{ current.name
        }}<span
          >{{ current.phrase
          }}<svg
            v-if="current.phrase"
            viewBox="0 0 145 12"
            fill="none"
            aria-hidden="true"
            preserveAspectRatio="none"
          >
            <path d="M2 10C37 1 97 -2 143 7C111 4 42 8 2 12Z" fill="currentColor" /></svg
        ></span>
      </h1>
      <p>{{ current.product.origin }}<i />{{ current.text }}</p>
      <div class="banner-action">
        <button class="btn primary ts-button" @click="viewing = current.product.id">
          立即选购<ArrowRight :size="17" />
        </button>
        <span class="offer-price"
          ><strong><small>¥</small>{{ brief(current.product.price) }}</strong
          ><span> / {{ current.product.unit.split('/')[0].trim() }}</span></span
        >
      </div>
    </div>
    <template v-if="slides.length > 1">
      <div class="banner-dots">
        <button
          v-for="(s, i) in slides"
          :key="s.name"
          :class="{ active: s.name === current.name }"
          :aria-label="'切换到' + s.name"
          @click="index = i"
        ></button>
      </div>
      <div class="banner-arrows">
        <button aria-label="上一张" @click="turn(-1)"><ChevronLeft :size="19" /></button>
        <button aria-label="下一张" @click="turn(1)"><ChevronRight :size="19" /></button>
      </div>
    </template>
  </section>
</template>
