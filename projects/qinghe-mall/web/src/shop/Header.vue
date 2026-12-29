<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search,
  ShoppingCart,
  UserRound,
  Heart,
  Store,
  ChevronDown,
  LogOut,
  MapPin,
  ClipboardList,
  House,
  LayoutGrid,
  X,
} from 'lucide-vue-next'
import Logo from '../components/Logo.vue'
import { session } from '../http'
import { cartOpen, cartCount, requireLogin, logout, ask, run, catalog } from '../store'

const router = useRouter()
const route = useRoute()
const text = ref('')
const userOpen = ref(false)
const searchOpen = ref(false)
const searchInput = ref<HTMLInputElement>()
const member = computed(() => session.value.customer)
const hot = computed(() =>
  ['草莓', '牛排', '牛奶', '可颂', '三文鱼'].filter((s) =>
    catalog.value.products.some((p) => p.name.includes(s))
  )
)
watch(
  () => route.fullPath,
  () => {
    userOpen.value = searchOpen.value = false
    text.value = String(route.query.q || '')
  },
  { immediate: true }
)
function search(value = text.value) {
  text.value = value.trim()
  searchOpen.value = false
  searchInput.value?.blur()
  router.push({ path: '/products', query: text.value ? { q: text.value } : {} })
}
function profile() {
  if (!member.value) return requireLogin()
  userOpen.value = !userOpen.value
}
function blur(e: FocusEvent) {
  if (!(e.currentTarget as HTMLElement).contains(e.relatedTarget as Node | null)) searchOpen.value = false
}
async function exit() {
  userOpen.value = false
  if (await ask('退出登录', '你的订单、购物车和收藏会保留在当前账号中。', '退出登录')) {
    await run('logout', async () => {
      await logout()
      await router.push('/')
    })
  }
}
</script>
<template>
  <header class="site-head">
    <div class="wrap head-row">
      <RouterLink to="/" class="brand-link" aria-label="青禾市集首页"><Logo /></RouterLink>
      <nav class="topnav" aria-label="商城导航">
        <RouterLink to="/">首页</RouterLink>
        <RouterLink to="/products">全部商品</RouterLink>
        <RouterLink to="/orders">我的订单</RouterLink>
      </nav>
      <form
        class="search-bar"
        role="search"
        @submit.prevent="search()"
        @keydown.esc="searchOpen = false"
        @focusout="blur"
      >
        <button aria-label="搜索" type="submit"><Search :size="19" /></button>
        <input
          ref="searchInput"
          v-model="text"
          maxlength="60"
          aria-label="搜索商品"
          placeholder="搜索新鲜好物"
          autocomplete="off"
          @focus="searchOpen = true"
        />
        <button v-if="text" class="clear" type="button" aria-label="清除搜索" @click="search('')">
          <X :size="16" />
        </button>
        <div v-if="searchOpen && hot.length" class="search-menu float-card">
          <small>{{ text ? '搜索建议' : '推荐搜索' }}</small>
          <div v-if="!text" class="hot-terms">
            <button type="button" v-for="term in hot" :key="term" @click="search(term)">{{ term }}</button>
          </div>
          <template v-else>
            <button
              type="button"
              class="suggestion"
              v-for="p in catalog.products.filter((p) => p.name.includes(text)).slice(0, 4)"
              :key="p.id"
              @click="search(p.name)"
            >
              <Search :size="14" />{{ p.name }}
            </button>
            <button type="submit" class="suggestion search-term">搜索“{{ text }}”</button>
          </template>
        </div>
      </form>
      <div class="head-tools">
        <RouterLink to="/favorites" class="icon fav-link" aria-label="我的收藏" title="我的收藏"
          ><Heart :size="22"
        /></RouterLink>
        <div class="user-wrap" @keydown.esc="userOpen = false">
          <button
            class="head-user"
            @click="profile"
            :aria-expanded="userOpen"
            :aria-label="member?.nickname || '登录'"
          >
            <span v-if="member" class="avatar">{{ member.nickname.slice(0, 1) }}</span>
            <UserRound v-else :size="22" />
            <span class="user-name">{{ member?.nickname || '登录' }}</span
            ><ChevronDown v-if="member" :size="14" />
          </button>
          <button
            v-if="userOpen"
            class="click-away"
            aria-label="收起菜单"
            tabindex="-1"
            @click="userOpen = false"
          ></button>
          <div v-if="userOpen" class="float-card user-menu">
            <RouterLink to="/account" @click="userOpen = false"><MapPin />个人中心</RouterLink>
            <RouterLink to="/favorites" @click="userOpen = false"><Heart />我的收藏</RouterLink>
            <RouterLink to="/orders" @click="userOpen = false"><ClipboardList />我的订单</RouterLink>
            <a href="#/admin" target="_blank" rel="noopener" @click="userOpen = false"><Store />商家后台</a>
            <button @click="exit"><LogOut />退出登录</button>
          </div>
        </div>
        <button class="cart-btn" aria-label="打开购物车" @click="cartOpen = true">
          <ShoppingCart :size="19" /><span>购物车</span><b>{{ cartCount > 99 ? '99+' : cartCount }}</b>
        </button>
      </div>
    </div>
  </header>
  <div v-if="!catalog.open" class="closed-notice">店铺休息中，可以浏览商品，暂不接受新订单。</div>
  <nav v-if="route.name !== 'checkout'" class="bottom-nav" aria-label="手机导航">
    <RouterLink to="/"><House />首页</RouterLink><RouterLink to="/products"><LayoutGrid />分类</RouterLink>
    <button @click="cartOpen = true" class="bottom-cart">
      <ShoppingCart />购物车<b v-if="cartCount">{{ cartCount > 99 ? '99+' : cartCount }}</b>
    </button>
    <RouterLink to="/orders"><ClipboardList />订单</RouterLink
    ><RouterLink to="/account"><UserRound />我的</RouterLink>
  </nav>
</template>
