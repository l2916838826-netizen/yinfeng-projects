<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowLeft,
  Plus,
  MapPin,
  ShoppingBasket,
  Truck,
  CheckCircle2,
  WalletCards,
  Info,
} from 'lucide-vue-next'
import {
  catalog,
  productById,
  basket,
  orderPreview,
  newAddress,
  editAddress,
  fee,
  cartOpen,
  run,
  busy,
  refreshBasket,
  refreshCatalog,
  selected,
} from '../store'
import { api, ApiError, session, money, brief, notify } from '../http'
import type { OrderView, OrderReceipt } from '../types'
import Empty from '../components/Empty.vue'
const router = useRouter()
const address = ref(basket.value.addresses[0]?.id || 0)
const items = computed(
  () => orderPreview.value?.items.map((l) => ({ ...l, p: productById.value.get(l.productId) })) || []
)
const subtotal = computed(() => items.value.reduce((sum, l) => sum + (l.p?.price || 0) * l.quantity, 0))
const total = computed(() => subtotal.value + fee(subtotal.value))
const invalid = computed(
  () => !catalog.value.open || !items.value.length || items.value.some((l) => !l.p || l.p.stock < l.quantity)
)
const remark = ref('')
function goBack() {
  const inCart = orderPreview.value?.fromCart
  if (window.history.state.back) router.back()
  else router.replace('/products')
  if (inCart) window.setTimeout(() => (cartOpen.value = true), 100)
}
function setAddress(e: Event) {
  address.value = (e as CustomEvent<number>).detail
}
onMounted(() => window.addEventListener('address-saved', setAddress))
onUnmounted(() => window.removeEventListener('address-saved', setAddress))

function submit() {
  run('order', async () => {
    const data = orderPreview.value
    if (!data || invalid.value) return
    if (!address.value) {
      notify('请先添加收货地址', 'info')
      newAddress()
      return
    }
    try {
      const result = await api<OrderView | OrderReceipt>('/me/orders', 'POST', {
        requestId: data.token,
        addressId: address.value,
        items: data.items,
        remark: remark.value.trim(),
        expectedTotal: total.value,
        fromCart: data.fromCart,
      }).catch(async (error) => {
        // 提交响应丢失时，先按原请求号查收据，避免因网络抖动重复下单。
        if (error instanceof ApiError && error.status === 0) {
          const receipt = await api<OrderReceipt>('/me/order-requests/' + data.token).catch(() => null)
          if (receipt) return receipt
        }
        throw error
      })
      orderPreview.value = null
      if ('requestId' in result) {
        await router.replace({ path: '/orders', query: { request: result.requestId } })
        return
      }
      if (data.fromCart)
        selected.value = selected.value.filter((id) => !data.items.some((l) => l.productId === id))
      await router.replace({ path: '/orders', query: { order: result.order.orderNo, pay: '1' } })
      await Promise.all([refreshBasket(), refreshCatalog()])
    } catch (error) {
      if (error instanceof ApiError && [400, 404, 409].includes(error.status))
        await Promise.all([refreshBasket(), refreshCatalog()])
      throw error
    }
  })
}
</script>
<template>
  <div class="page-top">
    <h1>确认订单</h1>
    <button class="link" @click="goBack"><ArrowLeft :size="16" />返回选购</button>
  </div>
  <Empty v-if="!orderPreview || !session.customer" title="请重新选择结算商品" hint="购物车中的商品已保留。">
    <button class="btn primary" @click="cartOpen = true">查看购物车</button>
  </Empty>
  <div v-else class="checkout">
    <div class="checkout-main">
      <section class="panel pad">
        <div class="line between">
          <h3><MapPin />收货地址</h3>
          <button class="link" @click="newAddress"><Plus :size="15" />新增地址</button>
        </div>
        <button v-if="!basket.addresses.length" class="add-addr" @click="newAddress">
          <Plus :size="20" />添加收货地址
        </button>
        <div v-else class="checkout-addresses">
          <div
            v-for="a in basket.addresses"
            :key="a.id"
            class="address-select"
            :class="{ active: address === a.id }"
          >
            <label
              ><input type="radio" name="address" :value="a.id" v-model="address" />
              <span
                ><strong>{{ a.recipient }}　{{ a.phone }}</strong>
                <em class="tag" v-if="a.isDefault">默认</em>
                <span class="detail-text">{{ a.area }} {{ a.detail }}</span>
              </span>
            </label>
            <button class="link" @click="editAddress = a">编辑</button>
          </div>
        </div>
      </section>
      <section class="panel pad">
        <h3><ShoppingBasket />商品清单</h3>
        <div class="order-line" v-for="l in items" :key="l.productId">
          <img v-if="l.p" :src="l.p.image" alt="" />
          <div class="grow">
            <b>{{ l.p?.name || '商品已下架' }}</b>
            <p class="subtle">{{ l.p?.unit }}</p>
            <span v-if="l.p && l.p.stock < l.quantity" class="warning-text">库存不足</span>
          </div>
          <span class="subtle">× {{ l.quantity }}</span
          ><strong>¥{{ money((l.p?.price || 0) * l.quantity) }}</strong>
        </div>
        <label class="field"
          >订单备注<input v-model="remark" maxlength="160" placeholder="选填，例如到达后请电话联系"
        /></label>
      </section>
    </div>
    <aside class="panel pad pay-summary">
      <h3><WalletCards />费用明细</h3>
      <div class="line between">
        <span>商品小计</span><span>¥{{ money(subtotal) }}</span>
      </div>
      <div class="line between">
        <span>配送费</span><span>{{ fee(subtotal) ? '¥' + money(fee(subtotal)) : '免配送费' }}</span>
      </div>
      <p class="soft-tip"><Truck :size="15" />商品满 ¥{{ brief(catalog.freeShipping) }} 免配送费</p>
      <div class="summary-total line between">
        应付合计<strong>¥{{ money(total) }}</strong>
      </div>
      <div class="payment-label"><CheckCircle2 :size="17" />本地模拟支付</div>
      <p class="muted payment-hint">
        <Info :size="15" />不会扣款或安排真实配送。<template v-if="session.asyncOrders"
          >提交后将排队确认库存。</template
        >请在订单生成后 {{ catalog.paymentMinutes }} 分钟内付款。
      </p>
      <button class="btn primary full" :disabled="busy.has('order') || invalid" @click="submit">
        {{ busy.has('order') ? '提交中…' : '提交订单' }}
      </button>
      <p v-if="invalid" class="form-error">请返回检查店铺营业状态与商品库存。</p>
    </aside>
  </div>
</template>
