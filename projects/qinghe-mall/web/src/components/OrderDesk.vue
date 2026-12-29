<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  RefreshCw,
  Search,
  Clock3,
  MapPin,
  ClipboardList,
  Check,
  Wallet,
  ChevronRight,
} from 'lucide-vue-next'
import type { OrderPage, OrderView, Status, Basket, Order } from '../types'
import { api, statusName, statusList, dateTime, money, notify, handleError } from '../http'
import { ask, basket, cartOpen, selected, run, busy, refreshCatalog } from '../store'
import Empty from './Empty.vue'
import Pager from './Pager.vue'
import Modal from './Modal.vue'
import '../styles/orders.css'

const props = defineProps<{ admin?: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const route = useRoute(),
  router = useRouter()
const url = props.admin ? '/admin/orders' : '/me/orders'
const list = ref<OrderPage>({ total: 0, page: 1, size: 8, orders: [] })
const filter = ref<Status | ''>(
  statusList.includes(route.query.status as Status) ? (route.query.status as Status) : ''
)
const q = ref(''),
  page = ref(1),
  loading = ref(false),
  first = ref(true)
const current = ref<OrderView | null>(null)
const mode = ref<'detail' | 'cancel' | 'pay'>('detail')
const reason = ref(''),
  now = ref(Date.now())
let timer = 0,
  sequence = 0,
  alive = true
async function load(target = page.value, quiet = false) {
  const id = ++sequence
  if (!quiet) loading.value = true
  const params = new URLSearchParams({ page: String(target), size: '8', q: q.value.trim() })
  if (filter.value) params.set('status', filter.value)
  try {
    const result = await api<OrderPage>(url + '?' + params)
    if (!alive || id !== sequence) return
    if (target > 1 && !result.orders.length) return void load(1)
    list.value = result
    page.value = target
    if (current.value && mode.value !== 'cancel') {
      const next = result.orders.find((x) => x.order.orderNo === current.value?.order.orderNo)
      if (next) current.value = next
      else current.value = await api<OrderView>(url + '/' + current.value.order.orderNo)
      if (current.value?.order.status !== 'UNPAID' && mode.value === 'pay') mode.value = 'detail'
    }
  } catch (err) {
    if (!quiet) handleError(err)
  } finally {
    if (id === sequence) {
      loading.value = false
      first.value = false
    }
  }
}
function clearSearch() {
  q.value = ''
  change('')
}
function change(status: Status | '') {
  filter.value = status
  load(1)
}
function open(entry: OrderView, kind: 'detail' | 'cancel' | 'pay' = 'detail') {
  current.value = entry
  mode.value = kind
  reason.value = ''
}
function close() {
  current.value = null
  mode.value = 'detail'
}
async function deepLink() {
  if (typeof route.query.order !== 'string') return
  try {
    const entry = await api<OrderView>(url + '/' + encodeURIComponent(route.query.order))
    if (alive)
      open(entry, route.query.pay && entry.order.status === 'UNPAID' && !props.admin ? 'pay' : 'detail')
  } catch (e) {
    handleError(e)
  }
  if (alive) await router.replace({ path: route.path })
}
function secondsLeft(s: string) {
  return Math.max(0, Math.ceil((new Date(s + '+08:00').getTime() - now.value) / 1000))
}
const remaining = computed(() => {
  if (!current.value) return ''
  const s = secondsLeft(current.value.order.expiresAt)
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0')
})
function actions(o: Order) {
  const result: { key: string; label: string; primary: boolean }[] = []
  function action(key: string, label: string, primary = true) {
    result.push({ key, label, primary })
  }
  if (props.admin) {
    if (['PAID', 'PACKING'].includes(o.status))
      action('cancel', o.status === 'PAID' ? '拒单' : '取消订单', false)
    if (o.status === 'PAID') action('accept', '接单')
    if (o.status === 'PACKING') action('ship', '开始配送')
  } else {
    if (['UNPAID', 'PAID'].includes(o.status)) action('cancel', '取消订单', false)
    if (['PAID', 'PACKING', 'SHIPPED'].includes(o.status)) action('remind', '催单', false)
    if (o.status === 'UNPAID') action('pay', '去付款')
    if (o.status === 'SHIPPED') action('receive', '确认收货')
    if (['CANCELLED', 'COMPLETED'].includes(o.status)) action('reorder', '再来一单')
  }
  return result
}
async function act(entry: OrderView, key: string) {
  if (key === 'pay' || key === 'cancel') return open(entry, key)
  if (key === 'receive' && !(await ask('确认收货', '请确认商品已收到。确认后订单将完成。', '确认收货')))
    return
  if (key === 'ship' && !(await ask('开始配送', '确认这笔订单已经完成备货并交给配送员。', '开始配送'))) return
  await perform(entry, key)
}
async function perform(entry: OrderView, key: string) {
  await run('orderAction', async () => {
    const path = url + '/' + entry.order.orderNo + '/' + key
    if (key === 'reorder') {
      basket.value = await api<Basket>(path, 'POST')
      selected.value = entry.items.map((item) => item.productId)
      await refreshCatalog()
      close()
      cartOpen.value = true
      notify('已按当前价格加入购物车')
      return
    }
    try {
      const next = await api<OrderView>(
        path,
        'POST',
        key === 'cancel' ? { reason: reason.value.trim() } : undefined
      )
      const messages: Record<string, string> = {
        pay: '模拟支付成功',
        cancel: '订单已取消',
        receive: '已确认收货',
        accept: '已接单，请尽快备货',
        ship: '已开始配送',
        remind: '已提醒商家',
      }
      if (key === 'pay' && next.order.status === 'CANCELLED') notify('订单已超时，未扣款', 'info')
      else notify(messages[key])
      if (current.value) open(next)
      emit('changed')
      await refreshCatalog()
    } finally {
      await load(page.value, true)
    }
  })
}
function tick() {
  now.value = Date.now()
  if (!document.hidden && Math.floor(now.value / 1000) % 15 === 0) load(page.value, true)
}
function onVisibility() {
  if (!document.hidden) load(page.value, true)
}
function onLive() {
  load(page.value, true)
}
onMounted(() => {
  load()
  deepLink()
  timer = window.setInterval(tick, 1000)
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('merchant-notice', onLive)
})
onUnmounted(() => {
  alive = false
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('merchant-notice', onLive)
})
watch(() => route.query.order, deepLink)
watch(
  () => route.query.status,
  (status) => {
    if (statusList.includes(status as Status)) change(status as Status)
  }
)
</script>
<template>
  <div class="order-desk">
    <div class="order-tools">
      <nav class="tab-strip" aria-label="订单状态">
        <button :class="{ active: !filter }" @click="change('')">全部订单</button>
        <button v-for="s in statusList" :key="s" :class="{ active: filter === s }" @click="change(s)">
          {{ statusName[s] }}
        </button>
      </nav>
      <div class="line">
        <form class="filter-search" @submit.prevent="load(1)">
          <input
            type="search"
            v-model="q"
            maxlength="65"
            aria-label="搜索订单"
            :placeholder="admin ? '订单号、商品或收件人' : '搜索商品或订单号'"
            @search="load(1)"
          />
          <button aria-label="执行搜索"><Search :size="17" /></button>
        </form>
        <button class="icon" title="刷新订单" aria-label="刷新订单" @click="load()">
          <RefreshCw :class="{ spin: loading }" :size="17" />
        </button>
      </div>
    </div>
    <div v-if="first" class="loading-placeholder">正在读取订单…</div>
    <Empty
      v-else-if="!list.orders.length"
      :title="filter || q ? '没有找到相关订单' : '还没有订单'"
      :hint="admin ? '有新订单时，这里会自动更新。' : ''"
    >
      <template #icon><ClipboardList :size="34" /></template>
      <button class="btn" v-if="filter || q" @click="clearSearch">查看全部订单</button>
      <RouterLink class="btn primary" v-else-if="!admin" to="/products">去逛逛</RouterLink>
    </Empty>
    <article class="panel order-row" v-for="entry in list.orders" :key="entry.order.id">
      <header>
        <span>{{ dateTime(entry.order.createdAt) }}</span>
        <span class="order-code">订单号　{{ entry.order.orderNo }}</span>
        <strong :class="'status ' + entry.order.status">{{ statusName[entry.order.status] }}</strong>
      </header>
      <button class="order-summary" @click="open(entry)">
        <span class="order-pics">
          <img
            v-for="item in entry.items.slice(0, 3)"
            :key="item.productId"
            :src="item.image"
            :alt="item.name"
          />
        </span>
        <span class="order-abstract">
          <b>{{ entry.items.map((item) => item.name).join('、') }}</b>
          <span>{{
            admin
              ? entry.order.recipient + ' · ' + entry.order.phone
              : '共 ' + entry.items.reduce((n, l) => n + l.quantity, 0) + ' 件商品'
          }}</span>
          <em
            v-if="admin && entry.order.remindedAt && !['CANCELLED', 'COMPLETED'].includes(entry.order.status)"
            >顾客于 {{ dateTime(entry.order.remindedAt) }} 催单</em
          >
        </span>
        <strong>¥{{ money(entry.order.total) }}</strong
        ><ChevronRight :size="17" />
      </button>
      <div class="order-controls">
        <span v-if="entry.order.status === 'CANCELLED' && entry.order.paidAt" class="subtle small"
          >已模拟退款</span
        >
        <button class="link" @click="open(entry)">订单详情</button>
        <button
          class="btn compact"
          :class="{ primary: a.primary }"
          v-for="a in actions(entry.order)"
          :key="a.key"
          @click="act(entry, a.key)"
          :disabled="busy.has('orderAction')"
        >
          {{ a.label }}
        </button>
      </div>
    </article>
    <Pager v-bind="{ total: list.total, size: list.size, page }" @go="load($event)" />
    <Modal
      v-if="current"
      :title="mode === 'pay' ? '订单支付' : mode === 'cancel' ? '取消订单' : '订单详情'"
      :custom="mode === 'detail' ? 'order-detail' : 'order-prompt'"
      @close="close"
    >
      <div v-if="mode === 'pay'" class="pay-modal pad">
        <div class="soft-icon"><Wallet :size="26" /></div>
        <p>待支付金额</p>
        <h2>¥{{ money(current.order.total) }}</h2>
        <p class="line"><Clock3 :size="15" />剩余付款时间 {{ remaining }}</p>
        <div class="payment-label"><Check :size="18" />模拟支付 · 不会真实扣款</div>
        <button
          class="btn primary full"
          :disabled="busy.has('orderAction') || remaining === '0:00'"
          @click="perform(current, 'pay')"
        >
          {{ remaining === '0:00' ? '已过支付时限' : '确认模拟支付' }}
        </button>
        <button class="link subtle" @click="close">稍后付款</button>
      </div>
      <form v-else-if="mode === 'cancel'" class="pad form-stack" @submit.prevent="perform(current, 'cancel')">
        <p class="muted">取消后将释放库存。{{ current.order.paidAt ? '本单将自动模拟原路退款。' : '' }}</p>
        <label
          >取消原因<textarea
            rows="3"
            v-model="reason"
            data-focus
            maxlength="120"
            required
            placeholder="请填写取消原因"
          ></textarea>
        </label>
        <div class="actions">
          <button type="button" class="btn" @click="mode = 'detail'">保留订单</button>
          <button class="btn danger" :disabled="busy.has('orderAction') || !reason.trim()">确认取消</button>
        </div>
      </form>
      <div v-else class="order-body pad">
        <div class="between line">
          <h3 :class="'status ' + current.order.status">{{ statusName[current.order.status] }}</h3>
          <small class="muted">{{ current.order.orderNo }}</small>
        </div>
        <ol class="events">
          <li v-for="event in [...current.events].reverse()" :key="event.id">
            <b>{{ event.message }}</b
            ><time>{{ dateTime(event.createdAt) }}</time>
          </li>
        </ol>
        <div class="ship-to">
          <MapPin :size="19" />
          <div>
            <strong>{{ current.order.recipient }}　{{ current.order.phone }}</strong>
            <p>{{ current.order.address }}</p>
          </div>
        </div>
        <p v-if="current.order.remark" class="order-remark">备注　{{ current.order.remark }}</p>
        <div class="order-line" v-for="i in current.items" :key="i.productId">
          <img :src="i.image" alt="" />
          <div class="grow">
            <b>{{ i.name }}</b>
            <p class="subtle">{{ i.unit }} · ¥{{ money(i.price) }}</p>
          </div>
          <span>× {{ i.quantity }}</span
          ><strong>¥{{ money(i.price * i.quantity) }}</strong>
        </div>
        <div class="between line"><span>配送费</span>¥{{ money(current.order.shipping) }}</div>
        <div class="between line order-amount">
          订单合计<strong>¥{{ money(current.order.total) }}</strong>
        </div>
        <div v-if="actions(current.order).length" class="actions">
          <button
            v-for="a in actions(current.order)"
            :key="a.key"
            class="btn"
            :class="{ primary: a.primary }"
            :disabled="busy.has('orderAction')"
            @click="act(current, a.key)"
          >
            {{ a.label }}
          </button>
        </div>
      </div>
    </Modal>
  </div>
</template>
