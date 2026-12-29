<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Heart, ShoppingCart, Truck, MapPin } from 'lucide-vue-next'
import Modal from '../components/Modal.vue'
import Stepper from '../components/Stepper.vue'
import { viewing, liked, favorite, catalog, requireLogin, preview, addToCart, inCart, run } from '../store'
import { money, brief } from '../http'
import type { Product } from '../types'
const props = defineProps<{ product: Product }>()
const qty = ref(1)
const router = useRouter()
function buy() {
  const line = { productId: props.product.id, quantity: qty.value }
  requireLogin(async () => {
    preview([line], false)
    await router.push('/checkout')
  })
}
async function add() {
  await run('add', async () => {
    const prior = inCart(props.product.id)
    await addToCart(props.product, qty.value)
    if (inCart(props.product.id) > prior) viewing.value = null
  })
}
</script>
<template>
  <Modal wide quiet :title="product.name" custom="product-detail" @close="viewing = null">
    <div class="detail-layout">
      <div class="detail-photo"><img :src="product.image" :alt="product.name" /></div>
      <div class="detail-content">
        <div class="between line">
          <span class="detail-origin"><MapPin :size="15" />{{ product.origin }}</span>
          <button
            class="icon heart"
            :aria-pressed="liked(product.id)"
            aria-label="收藏此商品"
            @click="favorite(product.id)"
          >
            <Heart :size="20" :fill="liked(product.id) ? 'currentColor' : 'none'" />
          </button>
        </div>
        <h2>{{ product.name }}</h2>
        <p>{{ product.description }}</p>
        <div class="prices">
          <strong><small>¥</small>{{ money(product.price) }}</strong>
          <del v-if="product.price < product.listPrice">¥{{ brief(product.listPrice) }}</del>
        </div>
        <div class="detail-meta">
          <div>
            <span>规格</span><b>{{ product.unit }}</b>
          </div>
          <div>
            <span>配送</span><b><Truck :size="15" />满 ¥{{ brief(catalog.freeShipping) }} 免配送费</b>
          </div>
          <div>
            <span>数量</span><Stepper :value="qty" :max="product.stock" @change="qty = $event" /><small
              >库存 {{ product.stock }}</small
            >
          </div>
        </div>
        <div class="line buy-actions">
          <button class="btn tinted" :disabled="!product.stock || !catalog.open" @click="add">
            <ShoppingCart :size="18" />加入购物车
          </button>
          <button class="btn primary" :disabled="!product.stock || !catalog.open" @click="buy">
            {{ product.stock ? '立即购买' : '已售罄' }}
          </button>
        </div>
      </div>
    </div>
  </Modal>
</template>
