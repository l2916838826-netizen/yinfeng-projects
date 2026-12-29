<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowUpRight,
  Download,
  RefreshCw,
  ShoppingBag,
  PackageCheck,
  Wallet,
  Users,
  Boxes,
  ChartNoAxesCombined,
  ChevronRight,
} from 'lucide-vue-next'
import { api, money, brief, handleError } from '../http'
import type { Report, Catalog } from '../types'

const props = defineProps<{ revision: number; catalog?: Catalog }>()
const router = useRouter()
const data = ref<Report>()
const span = ref(7)
const metric = ref<'revenue' | 'paid' | 'newUsers'>('revenue')
const options = [
  { key: 'revenue', name: '实收金额' },
  { key: 'paid', name: '有效支付' },
  { key: 'newUsers', name: '新增顾客' },
] as const
const loading = ref(false)
const focus = ref<number | null>(null)
const failed = ref(false)
let seq = 0,
  timer = 0
async function load() {
  const id = ++seq
  loading.value = true
  try {
    const next = await api<Report>('/admin/report?days=' + span.value)
    if (seq === id) {
      data.value = next
      focus.value = null
      failed.value = false
    }
  } catch (e) {
    failed.value = true
    handleError(e)
  } finally {
    if (seq === id) loading.value = false
  }
}
watch(() => props.revision, load)
watch(span, load)
onMounted(() => {
  load()
  timer = window.setInterval(() => {
    if (!document.hidden) load()
  }, 60000)
})
onUnmounted(() => window.clearInterval(timer))
const jobs = computed(() => {
  const s = data.value?.summary
  if (!s) return []
  return [
    { label: '待接单', value: s.pending, path: '/admin/orders?status=PAID' },
    { label: '备货中', value: s.packing, path: '/admin/orders?status=PACKING' },
    { label: '配送中', value: s.shipping, path: '/admin/orders?status=SHIPPED' },
    { label: '库存预警', value: s.lowStock, path: '/admin/products?low=1' },
  ]
})
const cards = computed(() => {
  const rows = data.value?.days || []
  const add = (key: 'orders' | 'paid' | 'revenue' | 'newUsers') => rows.reduce((a, r) => a + r[key], 0)
  return [
    { name: '实收金额', value: '¥' + money(add('revenue')), icon: Wallet },
    { name: '下单笔数', value: add('orders'), icon: ShoppingBag },
    { name: '有效支付笔数', value: add('paid'), icon: PackageCheck },
    { name: '新增顾客', value: add('newUsers'), icon: Users },
  ]
})
const low = computed(
  () =>
    props.catalog?.products
      .filter((p) => p.available && p.stock <= 10)
      .sort((a, b) => a.stock - b.stock)
      .slice(0, 6) || []
)
const points = computed(() => {
  const rows = data.value?.days || []
  const max = Math.max(1, ...rows.map((d) => d[metric.value]))
  const pad = metric.value === 'revenue' ? 100 : 1
  const unit = Math.max(pad, Math.ceil(max / (4 * pad)) * pad)
  const line = rows.map((d, i) => ({
    label: d.date.slice(5),
    value: d[metric.value],
    x: (100 * i) / Math.max(rows.length - 1, 1),
    y: 100 - (100 * d[metric.value]) / (4 * unit),
  }))
  const coords = line.map((p) => p.x + ',' + p.y).join(' ')
  return {
    line,
    coords,
    axis: [4, 3, 2, 1, 0].map((v) => (metric.value === 'revenue' ? brief(unit * v) : unit * v)),
  }
})
const hover = computed(() => (focus.value === null ? null : points.value.line[focus.value]))
function move(e: PointerEvent) {
  const box = (e.currentTarget as HTMLElement).getBoundingClientRect()
  focus.value = Math.max(
    0,
    Math.min(
      points.value.line.length - 1,
      Math.round(((e.clientX - box.x) / box.width) * (points.value.line.length - 1))
    )
  )
}
</script>
<template>
  <div class="dashboard">
    <section class="panel task-panel" v-if="data">
      <h3>门店待办</h3>
      <div class="jobs">
        <button v-for="j in jobs" :key="j.label" @click="router.push(j.path)">
          <span>{{ j.label }}</span
          ><b>{{ j.value }}</b
          ><ChevronRight :size="16" />
        </button>
      </div>
    </section>
    <div class="admin-bar">
      <h3>经营数据</h3>
      <div class="line">
        <select aria-label="统计周期" v-model.number="span">
          <option :value="7">近 7 天</option>
          <option :value="30">近 30 天</option>
          <option :value="90">近 90 天</option>
        </select>
        <button class="icon reload" aria-label="刷新数据" title="刷新" @click="load">
          <RefreshCw :class="{ spin: loading }" :size="16" />
        </button>
        <a class="btn primary compact" :href="'/api/admin/report.xlsx?days=' + span" download
          ><Download :size="16" />导出 Excel</a
        >
      </div>
    </div>
    <div class="panel pad" v-if="failed">
      数据获取失败，<button class="link" @click="load">重新获取</button>
    </div>
    <div v-else-if="!data" class="loading-placeholder">正在读取经营数据…</div>
    <template v-else>
      <div class="metrics">
        <div v-for="(c, i) in cards" :key="c.name" class="panel metric">
          <div class="line between">
            <span>{{ c.name }}</span
            ><component :is="c.icon" :size="19" />
          </div>
          <strong>{{ c.value }}</strong>
          <small v-if="i === 0">含配送费，扣除已取消订单</small>
        </div>
      </div>
      <div class="dash-grid">
        <section class="panel pad trend">
          <div class="line between">
            <h3>经营趋势</h3>
            <select v-model="metric" aria-label="图表指标">
              <option v-for="m in options" :value="m.key" :key="m.key">{{ m.name }}</option>
            </select>
          </div>
          <div class="chart-area">
            <div class="axis">
              <span v-for="label in points.axis" :key="label">{{ label }}</span>
            </div>
            <div class="plot" @pointermove="move" @pointerleave="focus = null">
              <span v-for="i in 5" :key="i" class="gridline" :style="{ top: (i - 1) * 25 + '%' }"></span>
              <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="经营趋势折线图">
                <defs>
                  <linearGradient id="plot-fill" x1="0" x2="0" y1="0" y2="1">
                    <stop stop-color="#13a365" stop-opacity=".21" />
                    <stop offset="1" stop-color="#13a365" stop-opacity=".015" />
                  </linearGradient>
                </defs>
                <polygon :points="'0,100 ' + points.coords + ' 100,100'" fill="url(#plot-fill)" />
                <polyline
                  :points="points.coords"
                  fill="none"
                  stroke="#158256"
                  stroke-linejoin="round"
                  stroke-width="2.6"
                  vector-effect="non-scaling-stroke"
                />
              </svg>
              <template v-for="(p, i) in points.line" :key="p.label">
                <span
                  v-if="span === 7 || focus === i"
                  class="chart-dot"
                  :style="{ left: p.x + '%', top: p.y + '%' }"
                ></span>
                <span
                  v-if="
                    i === 0 ||
                    i === points.line.length - 1 ||
                    ((span === 7 ? i % 2 : i % Math.ceil(span / 5)) === 0 && p.x < 92)
                  "
                  class="tick"
                  :style="{ left: p.x + '%' }"
                  >{{ p.label }}</span
                >
              </template>
              <div
                v-if="hover"
                class="tip"
                :style="{ left: Math.min(80, Math.max(18, hover.x)) + '%', top: hover.y + '%' }"
              >
                {{ hover.label }}　{{ metric === 'revenue' ? '¥' + money(hover.value) : hover.value }}
              </div>
            </div>
          </div>
          <p class="muted chart-note">按支付日统计有效订单，已取消的订单不计入实收。</p>
        </section>
        <section class="panel pad rankings">
          <div class="line between">
            <h3>商品销量排行</h3>
            <span class="subtle">近 {{ span }} 天</span>
          </div>
          <div v-if="!data.top.length" class="chart-empty">
            <ChartNoAxesCombined :size="32" />
            <p>暂无已付款商品</p>
            <a class="link" href="#/" target="_blank" rel="noopener">去商城下单<ArrowUpRight :size="14" /></a>
          </div>
          <div v-else class="rank-list">
            <div class="rank" v-for="(item, i) in data.top" :key="item.productId">
              <span>{{ i + 1 }}</span
              ><img :src="item.image" alt="" />
              <div class="grow">
                <b>{{ item.name }}</b
                ><small>¥{{ money(item.revenue) }}</small>
              </div>
              <b>{{ item.quantity }} 份</b>
            </div>
          </div>
        </section>
      </div>
      <section class="panel pad low-stock">
        <div class="line between">
          <h3>库存预警 <small>在售库存 ≤ 10</small></h3>
          <RouterLink class="link" to="/admin/products?low=1">管理库存<ChevronRight :size="15" /></RouterLink>
        </div>
        <p class="muted" v-if="!low.length">目前在售商品库存充足。</p>
        <div class="short-stock" v-else>
          <RouterLink v-for="p in low" :key="p.id" :to="{ path: '/admin/products', query: { q: p.name } }">
            <img :src="p.image" alt="" />
            <div class="grow">
              <b>{{ p.name }}</b
              ><small>剩余 {{ p.stock }} 份</small>
            </div>
            <Boxes :size="17" />
          </RouterLink>
        </div>
      </section>
    </template>
  </div>
</template>
