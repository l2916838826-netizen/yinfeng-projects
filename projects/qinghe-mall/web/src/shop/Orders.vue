<script setup lang="ts">
import { ClipboardList } from 'lucide-vue-next'
import { session } from '../http'
import { requireLogin } from '../store'
import Empty from '../components/Empty.vue'
import OrderDesk from '../components/OrderDesk.vue'
</script>
<template>
  <div class="page-top"><h1>我的订单</h1></div>
  <OrderDesk v-if="session.customer" />
  <Empty v-else title="登录后查看订单" hint="跟踪配送进度，或再买一次喜欢的商品。">
    <template #icon><ClipboardList :size="36" /></template>
    <button class="btn primary" @click="requireLogin()">登录 / 注册</button>
  </Empty>
</template>
