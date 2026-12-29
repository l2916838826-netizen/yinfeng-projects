<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ChevronRight,
  ArrowUpDown,
  ArrowDown,
  ArrowUp,
  SearchX,
  Heart,
  LayoutGrid,
  Leaf,
  Trash2,
} from 'lucide-vue-next'
import { catalog, basket, liked, favorite, productById } from '../store'
import { brief } from '../http'
import Banner from './Banner.vue'
import ProductCard from './ProductCard.vue'
import Empty from '../components/Empty.vue'

const route = useRoute(),
  router = useRouter()
const home = computed(() => route.name === 'home')
const favorites = computed(() => route.name === 'favorites')
const active = computed(() => Number(route.query.category) || 0)
const keyword = computed(() => String(route.query.q || '').trim())
const current = computed(() => catalog.value.categories.find((c) => c.id === active.value))
const sort = ref<'default' | 'priceUp' | 'priceDown' | 'sold' | 'new'>('default')
const inStock = ref(false)
const onDeal = ref(false)
const count = ref(15)
const selectedTitle = computed(() =>
  favorites.value
    ? '我的收藏'
    : keyword.value
      ? '“' + keyword.value + '”的搜索结果'
      : current.value?.name || '全部商品'
)
const selectedProducts = computed(() => {
  let list = catalog.value.products.slice()
  if (favorites.value) list = list.filter((p) => liked(p.id))
  if (active.value) list = list.filter((p) => p.categoryId === active.value)
  if (keyword.value) {
    const words = keyword.value.toLowerCase().split(/\s+/)
    list = list.filter((p) =>
      words.every((w) =>
        [p.name, p.categoryName, p.origin, p.unit, p.badge].join(' ').toLowerCase().includes(w)
      )
    )
  }
  if (inStock.value) list = list.filter((p) => p.stock)
  if (onDeal.value) list = list.filter((p) => p.price < p.listPrice)
  if (sort.value === 'priceUp') list.sort((a, b) => a.price - b.price)
  if (sort.value === 'priceDown') list.sort((a, b) => b.price - a.price)
  if (sort.value === 'sold') list.sort((a, b) => b.sold - a.sold)
  if (sort.value === 'new') list.sort((a, b) => b.id - a.id)
  if (home.value) {
    const picks = list.filter((p) => p.featured)
    return picks.length ? picks : list.slice(0, 10)
  }
  return list
})
const unavailable = computed(() =>
  favorites.value ? basket.value.favorites.filter((id) => !productById.value.has(id)) : []
)
const shown = computed(() => selectedProducts.value.slice(0, count.value))
watch(
  () => route.fullPath,
  () => {
    sort.value = 'default'
    count.value = 15
    inStock.value = onDeal.value = false
  }
)
function category(id = 0) {
  router.push({ path: '/products', query: id ? { category: id } : {} })
}
function clear() {
  inStock.value = onDeal.value = false
  sort.value = 'default'
  if (!favorites.value) category()
}
</script>
<template>
  <Banner v-if="home" />
  <div v-else class="crumb">
    <RouterLink to="/">首页</RouterLink><ChevronRight :size="14" /><span>{{
      favorites ? '我的收藏' : '商品选购'
    }}</span>
  </div>
  <nav v-if="!favorites" aria-label="商品分类" class="categories" :class="{ catalogue: !home }">
    <button v-if="!home" class="category" :class="{ selected: !active && !keyword }" @click="category()">
      <span class="all-cat"><LayoutGrid :size="26" /></span><span>全部商品</span>
    </button>
    <button
      v-for="c in catalog.categories"
      :key="c.id"
      class="category"
      :class="{ selected: active === c.id }"
      @click="category(c.id)"
    >
      <img :src="c.icon" alt="" width="60" height="60" /><span>{{ c.name }}</span>
    </button>
    <button v-if="home" class="category" @click="category()">
      <span class="all-cat"><LayoutGrid :size="26" /></span><span>全部分类</span>
    </button>
  </nav>

  <section class="catalog-section" :class="{ home }">
    <div v-if="home" class="section-head">
      <h2 class="section-heading">
        今日精选<svg aria-hidden="true" viewBox="0 0 30 30">
          <path d="M12.7 23C11.9 13.5 17.6 6 28 5c.2 10.6-6 17.7-15.3 18Z" fill="#138453" />
          <path d="M10 20C4.2 19 1.3 14.9 1 8.5 8.4 9 11.2 13.5 10 20Z" fill="#8bba36" />
        </svg>
      </h2>
      <RouterLink class="see-all" to="/products">查看全部 <ChevronRight :size="16" /></RouterLink>
    </div>
    <div v-else class="result-header">
      <div class="section-head">
        <h2>
          {{ selectedTitle }}<small>{{ selectedProducts.length }} 件商品</small>
        </h2>
        <button v-if="keyword || active" class="see-all" @click="category()">
          全部商品<ChevronRight :size="15" />
        </button>
      </div>
      <div class="sort-bar">
        <div>
          <button :class="{ active: sort === 'default' }" @click="sort = 'default'">综合</button>
          <button :class="{ active: sort === 'sold' }" @click="sort = 'sold'">
            销量 <ArrowDown :size="14" />
          </button>
          <button
            :class="{ active: sort.startsWith('price') }"
            @click="sort = sort === 'priceUp' ? 'priceDown' : 'priceUp'"
          >
            价格 <ArrowUp v-if="sort === 'priceUp'" :size="14" /><ArrowDown
              v-else-if="sort === 'priceDown'"
              :size="14"
            /><ArrowUpDown v-else :size="14" />
          </button>
          <button :class="{ active: sort === 'new' }" @click="sort = 'new'">最新上架</button>
        </div>
        <div class="filters">
          <label><input type="checkbox" v-model="inStock" />仅看有货</label
          ><label><input type="checkbox" v-model="onDeal" />优惠商品</label>
        </div>
      </div>
    </div>
    <div v-if="shown.length" class="product-grid">
      <ProductCard v-for="(p, i) in shown" :key="p.id" :product="p" :eager="i < 5" />
    </div>
    <Empty
      v-else-if="favorites && !basket.favorites.length"
      title="还没有收藏商品"
      hint="点击商品上的爱心，喜欢的好物会留在这里。"
    >
      <template #icon><Heart :size="32" /></template
      ><RouterLink to="/products" class="btn primary">去逛逛</RouterLink>
    </Empty>
    <Empty v-else title="暂时没有符合条件的商品" hint="试试其他关键词，或清除筛选条件。">
      <template #icon><SearchX :size="34" /></template><button class="btn" @click="clear">清除筛选</button>
    </Empty>
    <div v-for="id in unavailable" :key="id" class="line between panel small-pad">
      商品 #{{ id }} 已下架 <button class="link" @click="favorite(id)"><Trash2 :size="16" /> 移出收藏</button>
    </div>
    <div v-if="shown.length < selectedProducts.length" class="more-row">
      <button class="btn" @click="count += 15">加载更多商品</button>
    </div>
    <div v-if="home && shown.length" class="more-row">
      <RouterLink class="btn" to="/products"
        ><Leaf :size="16" />浏览全部商品<ChevronRight :size="15"
      /></RouterLink>
    </div>
    <div class="shipping-tip" v-if="home">
      单笔商品满 ¥{{ brief(catalog.freeShipping) }} 免配送费，未满收取 ¥{{ brief(catalog.shippingFee) }}。
    </div>
  </section>
</template>
