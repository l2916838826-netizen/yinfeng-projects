<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, computed } from 'vue'
import { useRoute } from 'vue-router'
import { CheckCircle2, AlertCircle, Info, RefreshCw } from 'lucide-vue-next'
import { toast, session, api, handleError } from './http'
import type { Session } from './types'
import {
  initialize,
  dialog,
  decide,
  cartOpen,
  viewing,
  loginOpen,
  detail,
  editAddress,
  refreshBasket,
  refreshCatalog,
  passwordOpen,
} from './store'
import Logo from './components/Logo.vue'
import Empty from './components/Empty.vue'
import Modal from './components/Modal.vue'
import Header from './shop/Header.vue'
import ProductDetail from './shop/ProductDetail.vue'
import Cart from './shop/Cart.vue'
import Login from './components/Login.vue'
import Password from './components/Password.vue'
import AddressEditor from './shop/AddressEditor.vue'

const route = useRoute()
const admin = computed(() => route.name === 'admin')
const state = ref<'loading' | 'ok' | 'error'>('loading')
async function load() {
  state.value = 'loading'
  try {
    await initialize()
    state.value = 'ok'
  } catch {
    state.value = 'error'
  }
}
async function resume() {
  if (state.value !== 'ok' || document.hidden) return
  try {
    session.value = await api<Session>('/auth/session')
    await Promise.all([refreshBasket(), refreshCatalog()])
  } catch (e) {
    handleError(e)
  }
}
watch(
  () => route.fullPath,
  () => {
    viewing.value = null
    cartOpen.value = loginOpen.value = passwordOpen.value = false
    editAddress.value = null
  }
)
onMounted(() => {
  load()
  document.addEventListener('visibilitychange', resume)
})
onUnmounted(() => document.removeEventListener('visibilitychange', resume))
</script>

<template>
  <div v-if="state === 'loading'" class="splash"><Logo /><span class="loader" /></div>
  <Empty v-else-if="state === 'error'" title="暂时无法连接商城" hint="请确认青禾市集服务正在运行，再试一次。">
    <button class="btn primary" @click="load"><RefreshCw :size="16" />重新连接</button>
  </Empty>
  <template v-else>
    <div v-if="!admin" class="storefront">
      <Header />
      <main class="wrap shop-main"><RouterView /></main>
      <footer class="shop-footer">
        <div class="wrap footer-row">
          <div>
            <Logo /><span v-if="session.demo" class="demo-note"
              >本地演示商城 · 商品为示例，支付及配送均为模拟</span
            >
          </div>
          <div class="footer-links">
            <RouterLink to="/orders">我的订单</RouterLink><RouterLink to="/account">收货地址</RouterLink>
            <a href="#/admin" target="_blank" rel="noopener">商家后台</a>
          </div>
        </div>
      </footer>
      <ProductDetail v-if="detail" :key="detail.id" :product="detail" />
      <Cart v-if="cartOpen" />
      <Login v-if="loginOpen" />
      <AddressEditor v-if="editAddress" :address="editAddress" />
    </div>
    <RouterView v-else />
    <Password v-if="passwordOpen" :admin="admin" />
    <Modal v-if="dialog" :title="dialog.title" @close="decide(false)" custom="confirmation">
      <div class="pad">
        <p class="muted">{{ dialog.body }}</p>
        <div class="actions">
          <button class="btn" @click="decide(false)">返回</button>
          <button class="btn" :class="dialog.danger ? 'danger' : 'primary'" @click="decide(true)">
            {{ dialog.action }}
          </button>
        </div>
      </div>
    </Modal>
  </template>
  <Teleport to="body">
    <Transition name="toast" mode="out-in">
      <div v-if="toast.message" :key="toast.key" role="status" class="toast" :class="toast.type">
        <CheckCircle2 v-if="toast.type === 'ok'" :size="18" /><AlertCircle
          v-else-if="toast.type === 'error'"
          :size="18"
        /><Info v-else :size="18" />
        {{ toast.message }}
      </div>
    </Transition>
  </Teleport>
</template>
