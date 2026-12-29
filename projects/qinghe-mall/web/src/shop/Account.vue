<script setup lang="ts">
import { useRouter } from 'vue-router'
import {
  MapPin,
  Plus,
  Heart,
  ClipboardList,
  UserRound,
  KeyRound,
  LogOut,
  House,
  ChevronRight,
  Store,
} from 'lucide-vue-next'
import { session, api, notify } from '../http'
import {
  basket,
  ask,
  logout,
  passwordOpen,
  editAddress,
  requireLogin,
  newAddress,
  refreshBasket,
  run,
} from '../store'
import Empty from '../components/Empty.vue'
const router = useRouter()
async function remove(id: number) {
  if (await ask('删除地址', '删除后，下次结算时将不能选择此地址。', '确认删除', true)) {
    await api('/me/addresses/' + id, 'DELETE')
    await refreshBasket()
    notify('已删除地址')
  }
}
function setDefault(id: number) {
  run('default', async () => {
    await api('/me/addresses/' + id + '/default', 'PUT')
    await refreshBasket()
    notify('已设为默认收货地址')
  })
}
async function exit() {
  if (await ask('退出登录', '订单与收藏会保留在当前账号中。', '退出登录')) {
    await logout()
    await router.push('/')
  }
}
</script>
<template>
  <div class="page-top">
    <h1>个人中心</h1>
    <RouterLink class="link" to="/"><House :size="16" />返回首页</RouterLink>
  </div>
  <Empty v-if="!session.customer" title="登录后管理收货地址" hint="还可以查看订单并同步购物车。">
    <template #icon><UserRound :size="32" /></template>
    <div class="line">
      <button class="btn primary" @click="requireLogin()">登录 / 注册</button>
      <RouterLink to="/favorites" class="btn"><Heart :size="15" />我的收藏</RouterLink>
    </div>
  </Empty>
  <template v-else>
    <div class="account-panel panel">
      <span class="avatar">{{ session.customer.nickname.slice(0, 1) }}</span>
      <div class="grow">
        <h2>{{ session.customer.nickname }}</h2>
        <p class="subtle">{{ session.customer.username }}</p>
      </div>
      <div class="line">
        <button class="btn compact" @click="passwordOpen = true"><KeyRound :size="15" />修改密码</button>
        <button class="btn compact" @click="exit"><LogOut :size="15" />退出登录</button>
      </div>
    </div>
    <div class="shortcuts">
      <RouterLink class="panel" to="/orders"><ClipboardList />我的订单<ChevronRight /></RouterLink>
      <RouterLink class="panel" to="/favorites"
        ><Heart />我的收藏（{{ basket.favorites.length }}）<ChevronRight
      /></RouterLink>
      <a class="panel" href="#/admin" target="_blank" rel="noopener"><Store />商家后台<ChevronRight /></a>
    </div>
    <div class="page-top">
      <h2>收货地址</h2>
      <button class="btn primary compact" @click="newAddress"><Plus :size="15" />新增地址</button>
    </div>
    <Empty v-if="!basket.addresses.length" title="还没有收货地址"
      ><template #icon><MapPin :size="36" /></template
    ></Empty>
    <div v-else class="addr-grid">
      <article class="panel pad" v-for="a in basket.addresses" :key="a.id">
        <div class="line">
          <strong>{{ a.recipient }}</strong
          >{{ a.phone }}<em v-if="a.isDefault" class="tag">默认</em>
        </div>
        <p>{{ a.area }} {{ a.detail }}</p>
        <div class="line">
          <button class="link" @click="editAddress = a">编辑</button>
          <button class="link" v-if="!a.isDefault" @click="setDefault(a.id)">设为默认</button>
          <button class="link text-danger" @click="remove(a.id)">删除</button>
        </div>
      </article>
    </div>
  </template>
</template>
