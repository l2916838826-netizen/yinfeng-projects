<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Truck, Trash2, ArrowRight, ShoppingCart } from 'lucide-vue-next'
import Modal from '../components/Modal.vue'
import Empty from '../components/Empty.vue'
import Stepper from '../components/Stepper.vue'
import {
  cartOpen,
  cartCount,
  cartLines,
  validLines,
  selected,
  chosen,
  selectedTotal,
  fee,
  catalog,
  ask,
  quantity,
  requireLogin,
  preview,
  refreshCatalog,
  refreshBasket,
  run,
  serialize,
} from '../store'
import { brief, money, notify } from '../http'
const router = useRouter()
const all = computed(() => validLines.value.length > 0 && chosen.value.length === validLines.value.length)
const remaining = computed(() => Math.max(0, catalog.value.freeShipping - selectedTotal.value))
const loading = ref(false)
function toggleAll() {
  selected.value = all.value ? [] : validLines.value.map((l) => l.productId)
}
async function remove(pid: number, name?: string) {
  if (await ask('移出购物车', '确定移除' + (name ? '“' + name + '”' : '这件商品') + '吗？', '移除', true))
    await quantity(pid, 0)
}
function browse() {
  cartOpen.value = false
  router.push('/products')
}
async function checkout() {
  const ids = chosen.value.map((l) => l.productId)
  requireLogin(async () => {
    await run('cartCheckout', async () => {
      loading.value = true
      try {
        await serialize(async () => {
          await Promise.all([refreshCatalog(), refreshBasket()])
        })
        selected.value = ids
        if (!ids.length || chosen.value.length !== ids.length)
          return notify('有商品库存发生变化，请重新勾选', 'info')
        if (!catalog.value.open) return notify('店铺休息中，暂不接受新订单', 'info')
        preview(
          chosen.value.map(({ productId, quantity }) => ({ productId, quantity })),
          true
        )
        await router.push('/checkout')
      } finally {
        loading.value = false
      }
    })
  })
}
</script>
<template>
  <Modal side :title="'购物车（' + cartCount + '）'" @close="cartOpen = false" custom="cart-modal">
    <div class="cart-empty" v-if="!cartLines.length">
      <Empty title="购物车还是空的" hint="把喜欢的商品加入购物车，一起结算。">
        <template #icon><ShoppingCart :size="34" /></template>
        <button class="btn primary" @click="browse">去逛逛<ArrowRight :size="16" /></button>
      </Empty>
    </div>
    <template v-else>
      <div class="cart-tip">
        <div class="line">
          <Truck :size="17" />
          <span v-if="remaining > 0"
            >再选 <b>¥{{ money(remaining) }}</b> 可免配送费</span
          ><span v-else>已享受免配送费</span>
          <button v-if="remaining" class="link" @click="browse">去凑单<ArrowRight :size="14" /></button>
        </div>
        <div class="meter">
          <span :style="{ width: Math.min(100, (selectedTotal / catalog.freeShipping) * 100) + '%' }"></span>
        </div>
      </div>
      <div class="cart-scroll">
        <article v-for="l in cartLines" :key="l.productId" class="cart-line">
          <input
            type="checkbox"
            v-model="selected"
            :value="l.productId"
            :aria-label="'勾选商品' + l.productId"
            :disabled="!l.product || l.product.stock < l.quantity"
          />
          <img v-if="l.product" :src="l.product.image" :alt="l.product.name" />
          <div class="cart-desc">
            <div class="line between">
              <h4>{{ l.product?.name || '商品已下架' }}</h4>
              <button
                class="icon subtle remove"
                aria-label="移出购物车"
                @click="remove(l.productId, l.product?.name)"
              >
                <Trash2 :size="16" />
              </button>
            </div>
            <template v-if="l.product">
              <p>
                {{ l.product.unit }}
                <span v-if="l.quantity > l.product.stock" class="warning-text">
                  仅剩 {{ l.product.stock }} 件</span
                >
              </p>
              <div class="line between">
                <strong>¥{{ money(l.product.price * l.quantity) }}</strong>
                <Stepper :max="l.product.stock" :value="l.quantity" @change="quantity(l.productId, $event)" />
              </div>
            </template>
          </div>
        </article>
      </div>
      <div class="cart-foot">
        <div class="between line">
          <label class="check"
            ><input
              type="checkbox"
              :checked="all"
              @change="toggleAll"
              :disabled="!validLines.length"
            />全选</label
          >
          <span class="muted">配送费 {{ fee(selectedTotal) ? '¥' + brief(fee(selectedTotal)) : '¥0' }}</span>
        </div>
        <div class="line between">
          <div>
            合计 <strong>¥{{ money(selectedTotal + fee(selectedTotal)) }}</strong>
          </div>
          <button
            class="btn primary"
            @click="checkout"
            :disabled="!chosen.length || loading || !catalog.open"
          >
            去结算（{{ chosen.reduce((n, l) => n + l.quantity, 0) }}）
          </button>
        </div>
      </div>
    </template>
  </Modal>
</template>
