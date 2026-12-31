<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { CircleAlert, Clock3, RefreshCw, ShoppingCart, ChevronRight } from 'lucide-vue-next'
import { api, ApiError, dateTime, notify } from '../http'
import { cartOpen, refreshBasket, refreshCatalog, selected, validLines } from '../store'
import type { OrderReceipt } from '../types'

const props = defineProps<{ requestId: string }>()
const emit = defineEmits<{ settled: [] }>()
const router = useRouter()
const active = ref<OrderReceipt>()
const errorText = ref('')
const failed = computed(() => active.value?.state === 'FAILED')
let timer = 0
let tries = 0
let live = true

function schedule() {
  window.clearTimeout(timer)
  timer = window.setTimeout(check, Math.min(3000, 350 + tries++ * 180))
}

async function reconcile() {
  await Promise.allSettled([refreshCatalog(), refreshBasket()])
  const available = new Set(validLines.value.map((l) => l.productId))
  selected.value = selected.value.filter((id) => available.has(id))
}

async function check() {
  window.clearTimeout(timer)
  try {
    if (!props.requestId) {
      // 顾客离开等待页后，从订单列表仍可找回未完成的请求。
      const outstanding = await api<OrderReceipt[]>('/me/order-requests')
      if (!live) return
      if (active.value && !outstanding.some((r) => r.requestId === active.value?.requestId)) {
        const finished = await api<OrderReceipt>(
          '/me/order-requests/' + encodeURIComponent(active.value.requestId)
        )
        if (!live) return
        if (finished.state === 'FAILED') notify(finished.reason || '下单未成功，请重新确认。', 'error')
        await reconcile()
        if (live) emit('settled')
      }
      active.value = outstanding[0]
      if (active.value) schedule()
      return
    }
    const next = await api<OrderReceipt>('/me/order-requests/' + encodeURIComponent(props.requestId))
    if (!live) return
    errorText.value = ''
    active.value = next
    if (next.state === 'PENDING') {
      schedule()
      return
    }
    await reconcile()
    if (live && next.state === 'SUCCEEDED' && next.orderNo) {
      await router.replace({ path: '/orders', query: { order: next.orderNo, pay: '1' } })
    }
  } catch (e) {
    if (!live) return
    if (!props.requestId) {
      if (active.value) schedule()
      return
    }
    if (e instanceof ApiError && e.status === 404) {
      errorText.value = '没有找到这笔下单请求，请核对登录账号。'
      return
    }
    errorText.value = '暂时无法查询进度，正在重连。请勿重复下单。'
    schedule()
  }
}
function retry() {
  tries = 0
  errorText.value = ''
  void check()
}
async function backToCart() {
  await router.replace('/orders')
  cartOpen.value = true
}
onMounted(check)
onUnmounted(() => {
  live = false
  window.clearTimeout(timer)
})
</script>

<template>
  <section v-if="requestId" class="panel queue-panel" role="status" aria-live="polite">
    <span class="queue-symbol" :class="{ caution: failed || errorText }">
      <CircleAlert v-if="failed || errorText" :size="30" />
      <Clock3 v-else :size="30" />
    </span>
    <h2>{{ failed ? '本次未生成订单' : errorText ? '下单进度暂不可用' : '正在为你确认订单' }}</h2>
    <p class="muted">
      {{ active?.reason || errorText || '正在核对商品库存和金额，成功后会自动进入付款页。' }}
    </p>
    <div v-if="!failed && !errorText" class="queue-progress" aria-hidden="true"><i /></div>
    <small v-if="active && !failed" class="subtle"
      >提交时间 {{ dateTime(active.createdAt) }} · 无需重复提交</small
    >
    <div class="queue-actions">
      <button class="btn" @click="router.replace('/orders')">查看全部订单</button>
      <button v-if="errorText" class="btn primary" @click="retry"><RefreshCw :size="15" />重新查询</button>
      <button v-else-if="failed" class="btn primary" @click="backToCart">
        <ShoppingCart :size="16" />检查购物车
      </button>
    </div>
  </section>
  <button
    v-else-if="active"
    class="queue-banner"
    @click="router.push({ path: '/orders', query: { request: active.requestId } })"
  >
    <Clock3 :size="18" />有订单正在排队，查看进度<ChevronRight :size="16" />
  </button>
</template>

<style scoped>
.queue-panel {
  text-align: center;
  padding: clamp(38px, 6vw, 72px) 20px;
}
.queue-symbol {
  display: inline-grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--light);
  color: var(--green);
  margin-bottom: 20px;
}
.caution {
  background: #fff3e6;
  color: #ad4a0f;
}
.queue-panel p {
  margin: 10px 0;
}
.queue-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 26px;
}
.queue-progress {
  width: min(280px, 95%);
  height: 4px;
  margin: 22px auto 14px;
  background: var(--light);
  overflow: hidden;
  border-radius: 8px;
}
.queue-progress i {
  display: block;
  width: 40%;
  height: 100%;
  background: var(--green);
  border-radius: 8px;
  animation: waiting 1.5s ease-in-out infinite;
}
@keyframes waiting {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(250%);
  }
}
@media (prefers-reduced-motion: reduce) {
  .queue-progress i {
    animation: none;
    width: 100%;
    opacity: 0.5;
  }
}
.queue-banner {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 10px;
  color: var(--deep);
  padding: 14px;
  background: var(--light);
  border-radius: 12px;
  margin: 0 0 16px;
}
.queue-banner :last-child {
  margin-left: auto;
}
</style>
