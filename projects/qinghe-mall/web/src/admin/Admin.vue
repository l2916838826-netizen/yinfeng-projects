<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  LayoutDashboard,
  ClipboardList,
  ShoppingBag,
  Shapes,
  Users,
  ArrowUpRight,
  LogOut,
  KeyRound,
  Menu,
  X,
  Store,
  BellRing,
  ChevronRight,
} from 'lucide-vue-next'
import Login from '../components/Login.vue'
import Dashboard from './Dashboard.vue'
import Inventory from './Inventory.vue'
import Members from './Members.vue'
import OrderDesk from '../components/OrderDesk.vue'
import Logo from '../components/Logo.vue'
import { api, notify, session } from '../http'
import { ask, logout, passwordOpen, run, refreshCatalog } from '../store'
import type { Catalog } from '../types'
import '../styles/admin.css'

const route = useRoute(),
  router = useRouter()
const admin = computed(() => session.value.operator)
const manager = computed(() => admin.value?.userRole === 'ADMIN')
const nav = computed(() => [
  { id: 'overview', title: '经营概览', icon: LayoutDashboard },
  { id: 'orders', title: '订单管理', icon: ClipboardList },
  { id: 'products', title: '商品管理', icon: ShoppingBag },
  { id: 'categories', title: '分类管理', icon: Shapes },
  ...(manager.value ? [{ id: 'members', title: '账号管理', icon: Users }] : []),
])
const page = computed(() => nav.value.find((t) => t.id === route.params.tab) || nav.value[0])
const menu = ref(false)
const current = ref<Catalog>()
const connection = ref(false)
const notification = ref<{ kind: string; orderNo: string } | null>(null)
const updated = ref(0)
const messages: Record<string, string> = {
  PAID: '收到新订单',
  REMIND: '顾客发来催单提醒',
  CANCELLED: '订单已取消',
  COMPLETED: '顾客已确认收货',
}
let ws: WebSocket | undefined
let retry = 0
function stop() {
  window.clearTimeout(retry)
  if (ws) {
    ws.onclose = null
    ws.close()
    ws = undefined
  }
  connection.value = false
}
function connect() {
  if (!admin.value) return
  stop()
  const base = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(base + '://' + location.host + '/api/admin/live')
  ws.onopen = () => {
    connection.value = true
  }
  ws.onmessage = (e) => {
    const message = JSON.parse(e.data)
    if (message.kind === 'PING') return
    if (['PAID', 'REMIND', 'CANCELLED'].includes(message.kind)) notification.value = message
    else if (notification.value?.orderNo === message.orderNo) notification.value = null
    updated.value++
    window.dispatchEvent(new Event('merchant-notice'))
    reload()
  }
  ws.onclose = () => {
    connection.value = false
    if (admin.value) retry = window.setTimeout(connect, 6500)
  }
}
function reload() {
  return run('adminData', async () => {
    if (!admin.value) return
    current.value = await api<Catalog>('/admin/catalog')
  })
}
function changed() {
  updated.value++
  reload()
}
function launch() {
  if (admin.value) {
    reload()
    connect()
  } else stop()
}
function visible() {
  if (!document.hidden && admin.value) {
    changed()
    if (!connection.value) connect()
  }
}
watch(() => admin.value?.id, launch)
watch(
  () => route.fullPath,
  () => {
    menu.value = false
    notification.value = null
    reload()
  }
)
onMounted(() => {
  launch()
  document.addEventListener('visibilitychange', visible)
})
onUnmounted(() => {
  stop()
  document.removeEventListener('visibilitychange', visible)
})

async function exit() {
  if (await ask('退出商家后台', '退出后不会再收到新订单提醒。', '退出登录')) {
    await logout(true)
    await router.replace('/admin')
  }
}
async function changeState() {
  const value = !current.value?.open
  if (
    await ask(
      value ? '开始营业' : '暂停营业',
      value ? '顾客现在可以提交新订单。' : '暂停后不可提交新订单，已有订单仍可处理。',
      value ? '开始营业' : '暂停营业'
    )
  ) {
    await api('/admin/shop', 'PUT', { enabled: value })
    await Promise.all([reload(), refreshCatalog()])
    notify(value ? '门店已开始营业' : '门店已暂停营业')
  }
}
function editPassword() {
  passwordOpen.value = true
  menu.value = false
}
function gotoOrder() {
  if (notification.value) router.push({ path: '/admin/orders', query: { order: notification.value.orderNo } })
  notification.value = null
}
</script>
<template>
  <div v-if="!admin" class="admin-login">
    <div class="admin-login-photo"><img src="/images/orange.webp" alt="新鲜赣南脐橙" /></div>
    <Login admin />
  </div>
  <div v-else class="admin-shell">
    <button v-if="menu" class="nav-scrim" aria-label="关闭导航" @click="menu = false"></button>
    <aside class="admin-aside" :class="{ expanded: menu }">
      <div class="admin-brand">
        <RouterLink to="/admin"><Logo /></RouterLink
        ><button class="icon" @click="menu = false"><X :size="20" /></button>
      </div>
      <div class="admin-context"><Store :size="16" />商家后台</div>
      <nav>
        <RouterLink
          v-for="n in nav"
          :key="n.id"
          :to="n.id === 'overview' ? '/admin' : '/admin/' + n.id"
          :class="{ active: n.id === page.id }"
        >
          <component :is="n.icon" :size="19" />{{ n.title }}
        </RouterLink>
      </nav>
      <div class="admin-account">
        <div class="line">
          <span class="avatar">{{ admin.nickname.slice(0, 1) }}</span>
          <div>
            <b>{{ admin.nickname }}</b>
            <p>{{ manager ? '店长' : '店员' }}</p>
          </div>
        </div>
        <button @click="editPassword"><KeyRound :size="16" />修改密码</button>
        <button @click="exit"><LogOut :size="16" />退出登录</button>
      </div>
    </aside>
    <div class="admin-main">
      <header class="admin-head">
        <button class="icon open-nav" @click="menu = true" aria-label="展开导航"><Menu :size="22" /></button>
        <h1>{{ page.title }}</h1>
        <span class="live-status" :class="{ online: connection }">{{
          connection ? '实时提醒已连接' : '正在连接提醒'
        }}</span>
        <button
          v-if="current"
          :disabled="!manager"
          @click="changeState"
          class="shop-state"
          :class="{ closed: !current.open }"
          :title="manager ? '点击切换营业状态' : '店铺状态'"
        >
          <span class="switch" :class="{ on: current.open }"></span>{{ current.open ? '营业中' : '休息中' }}
        </button>
        <a class="btn compact to-shop" href="#/" target="_blank" rel="noopener"
          >查看商城<ArrowUpRight :size="15"
        /></a>
      </header>
      <div class="admin-content">
        <div class="notice-bar" v-if="notification">
          <BellRing :size="19" /><button @click="gotoOrder">
            {{ messages[notification.kind] }} · {{ notification.orderNo }} <ChevronRight :size="16" />
          </button>
          <button class="icon" @click="notification = null" aria-label="关闭提醒"><X :size="16" /></button>
        </div>
        <OrderDesk v-if="page.id === 'orders'" admin @changed="changed" />
        <Dashboard v-else-if="page.id === 'overview'" :revision="updated" :catalog="current" />
        <Inventory
          v-else-if="current && ['categories', 'products'].includes(page.id)"
          :key="page.id"
          :catalog="current"
          :categories="page.id === 'categories'"
          @changed="changed"
        />
        <Members v-else-if="page.id === 'members' && manager" />
      </div>
    </div>
  </div>
</template>
