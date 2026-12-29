<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Search, Plus, RefreshCw, PenLine, Trash2 } from 'lucide-vue-next'
import type { Product, Catalog, Category } from '../types'
import { api, money, notify, ApiError } from '../http'
import { ask, run, busy, refreshCatalog } from '../store'
import Modal from '../components/Modal.vue'
import Empty from '../components/Empty.vue'
import Pager from '../components/Pager.vue'
import ImageField from './ImageField.vue'

const props = defineProps<{ catalog: Catalog; categories: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const route = useRoute()
const query = ref(String(route.query.q || ''))
const categoryId = ref(0)
const state = ref(route.query.low ? 'low' : 'all')
const page = ref(1)
const size = 10
const uploading = ref(false)
const product = ref<Product | null>(null)
const category = ref<Category | null>(null)
const price = ref(''),
  listPrice = ref('')
const error = ref('')
const products = computed(() =>
  props.catalog.products
    .filter((p) => !categoryId.value || p.categoryId === categoryId.value)
    .filter(
      (p) =>
        state.value === 'all' ||
        (state.value === 'sale' && p.onSale) ||
        (state.value === 'hidden' && !p.onSale) ||
        (state.value === 'low' && p.available && p.stock <= 10) ||
        (state.value === 'featured' && p.featured)
    )
    .filter((p) =>
      (p.name + p.origin + p.categoryName).toLowerCase().includes(query.value.trim().toLowerCase())
    )
    .sort((a, b) => b.id - a.id)
)
const groups = computed(() => props.catalog.categories.filter((c) => c.name.includes(query.value.trim())))
const total = computed(() => (props.categories ? groups.value.length : products.value.length))
const start = computed(() => (page.value - 1) * size)
watch([query, categoryId, state], () => (page.value = 1))
watch(total, () => (page.value = Math.max(1, Math.min(Math.ceil(total.value / size), page.value))))
watch(
  () => route.query,
  () => {
    query.value = String(route.query.q || '')
    state.value = route.query.low ? 'low' : 'all'
  }
)
function reset() {
  query.value = ''
  categoryId.value = 0
  state.value = 'all'
}
function showProduct(p?: Product) {
  error.value = ''
  price.value = p ? money(p.price) : ''
  listPrice.value = p ? money(p.listPrice) : ''
  product.value = p
    ? { ...p }
    : {
        id: 0,
        name: '',
        categoryId: props.catalog.categories[0]?.id || 0,
        description: '',
        unit: '',
        origin: '',
        image: '',
        price: 0,
        listPrice: 0,
        stock: 100,
        badge: '',
        featured: false,
        onSale: true,
        categoryName: '',
        createdAt: '',
        sold: 0,
        version: 0,
        available: true,
      }
}
function showCategory(c?: Category) {
  error.value = ''
  category.value = c
    ? { ...c }
    : {
        id: 0,
        name: '',
        icon: '/images/c1.webp',
        sortNo: Math.min(9999, (props.catalog.categories.length + 1) * 10),
        enabled: true,
      }
}
function create() {
  if (props.categories) showCategory()
  else showProduct()
}
function close() {
  category.value = product.value = null
  error.value = ''
}
function changed(message: string) {
  emit('changed')
  void refreshCatalog()
  notify(message)
}
async function save() {
  await run('inventory', async () => {
    error.value = ''
    try {
      if (product.value) {
        const p = product.value
        if (!p.image) {
          error.value = '请上传商品图片或从图库选择。'
          return
        }
        const cents = Math.round(Number(price.value) * 100)
        const original = listPrice.value ? Math.round(Number(listPrice.value) * 100) : cents
        if (cents > original) {
          error.value = '划线价不能低于售价。'
          return
        }
        if (!p.id) reset()
        await api('/admin/products' + (p.id ? '/' + p.id : ''), p.id ? 'PUT' : 'POST', {
          ...p,
          price: cents,
          listPrice: original,
        })
        changed(p.id ? '商品已保存' : '已新增商品')
      } else if (category.value) {
        const c = category.value
        await api('/admin/categories' + (c.id ? '/' + c.id : ''), c.id ? 'PUT' : 'POST', c)
        changed(c.id ? '分类已保存' : '已新增分类')
      }
      close()
    } catch (e) {
      error.value = (e as Error).message
      if (e instanceof ApiError && e.status === 409) emit('changed')
    }
  })
}
async function toggle(p: Product) {
  if (
    p.onSale &&
    !(await ask('下架商品', '下架后顾客不能再购买“' + p.name + '”，已有订单仍可处理。', '确认下架'))
  )
    return
  await run('sale' + p.id, async () => {
    await api('/admin/products/' + p.id + '/sale', 'PUT', { enabled: !p.onSale })
    changed(p.onSale ? '商品已下架' : '商品已上架')
  })
}
async function toggleCategory(c: Category) {
  if (c.enabled && !(await ask('停用分类', '“' + c.name + '”下的商品会同时从商城隐藏。', '停用分类'))) return
  await api('/admin/categories/' + c.id, 'PUT', { ...c, enabled: !c.enabled })
  changed(c.enabled ? '分类已停用' : '分类已启用')
}
async function remove(c: Category) {
  if (!(await ask('删除分类', '确定要删除“' + c.name + '”吗？', '删除分类', true))) return
  await api('/admin/categories/' + c.id, 'DELETE')
  changed('分类已删除')
}
function count(id: number) {
  return props.catalog.products.filter((p) => p.categoryId === id).length
}
</script>
<template>
  <section>
    <div class="admin-bar inventory-bar">
      <div class="line toolbar">
        <div class="filter-search">
          <Search :size="16" /><input
            type="search"
            v-model="query"
            :placeholder="categories ? '搜索分类名称' : '搜索商品、产地或分类'"
            aria-label="搜索名称"
          />
        </div>
        <template v-if="!categories">
          <select v-model.number="categoryId" aria-label="分类筛选">
            <option :value="0">全部分类</option>
            <option v-for="c in catalog.categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
          <select v-model="state" aria-label="状态筛选">
            <option value="all">全部状态</option>
            <option value="sale">已上架</option>
            <option value="hidden">已下架</option>
            <option value="low">库存预警</option>
            <option value="featured">首页精选</option>
          </select>
        </template>
        <button type="button" class="link subtle" @click="reset">重置</button>
      </div>
      <div class="line">
        <button class="icon" title="刷新" aria-label="刷新列表" @click="emit('changed')">
          <RefreshCw :size="17" />
        </button>
        <button class="btn primary" @click="create">
          <Plus :size="16" />{{ categories ? '新增分类' : '新增商品' }}
        </button>
      </div>
    </div>
    <div class="panel table-panel" v-if="total">
      <div class="table-scroll">
        <table class="data-table" v-if="categories">
          <thead>
            <tr>
              <th>分类名称</th>
              <th>商品数</th>
              <th>排序</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in groups.slice(start, start + size)" :key="c.id">
              <td>
                <div class="line">
                  <img :src="c.icon" alt="" /><b>{{ c.name }}</b>
                </div>
              </td>
              <td>{{ count(c.id) }}</td>
              <td>{{ c.sortNo }}</td>
              <td>
                <span class="tag" :class="{ off: !c.enabled }">{{ c.enabled ? '已启用' : '已停用' }}</span>
              </td>
              <td>
                <div class="line">
                  <button class="link" @click="showCategory(c)"><PenLine :size="14" />编辑</button>
                  <button class="link" @click="toggleCategory(c)">{{ c.enabled ? '停用' : '启用' }}</button>
                  <button
                    class="link text-danger"
                    :disabled="count(c.id) > 0"
                    :title="count(c.id) ? '请先移走分类内的商品' : '删除分类'"
                    @click="remove(c)"
                  >
                    <Trash2 :size="14" />删除
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        <table v-else class="data-table">
          <thead>
            <tr>
              <th>商品与规格</th>
              <th>分类</th>
              <th>售价</th>
              <th>库存</th>
              <th>销量</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in products.slice(start, start + size)" :key="p.id">
              <td>
                <div class="line">
                  <img :src="p.image" alt="" />
                  <div class="table-name">
                    <b>{{ p.name }}</b> <small>{{ p.unit }} {{ p.featured ? ' · 首页精选' : '' }}</small>
                  </div>
                </div>
              </td>
              <td>{{ p.categoryName }}</td>
              <td>¥{{ money(p.price) }}</td>
              <td>
                <span :class="{ 'warning-text': p.stock <= 10 }">{{ p.stock }}</span>
              </td>
              <td>{{ p.sold }}</td>
              <td>
                <span class="tag" :class="{ off: !p.available, warn: p.available && p.stock === 0 }">
                  {{ !p.onSale ? '已下架' : !p.available ? '分类已停用' : !p.stock ? '售罄' : '已上架' }}
                </span>
              </td>
              <td>
                <div class="line">
                  <button class="link" @click="showProduct(p)"><PenLine :size="14" />编辑</button>
                  <button
                    class="link"
                    :class="{ 'text-danger': p.onSale }"
                    :disabled="busy.has('sale' + p.id)"
                    @click="toggle(p)"
                  >
                    {{ p.onSale ? '下架' : '上架' }}
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Pager :total="total" :size="size" :page="page" @go="page = $event" />
    </div>
    <Empty v-else title="没有符合条件的记录"><button class="btn" @click="reset">清除筛选</button></Empty>
    <Modal
      v-if="product || category"
      :title="(product?.id || category?.id ? '编辑' : '新增') + (product ? '商品' : '分类')"
      :custom="product ? 'inventory-modal' : ''"
      @close="close"
    >
      <form class="form-stack pad" @submit.prevent="save">
        <template v-if="product">
          <ImageField v-model="product.image" @pending="uploading = $event" />
          <div class="form-pair">
            <label class="field"
              >商品名称<input
                v-model.trim="product.name"
                required
                maxlength="64"
                data-focus
                placeholder="请输入商品名称"
            /></label>
            <label class="field"
              >商品分类<select v-model.number="product.categoryId" required>
                <option :value="0" disabled>选择分类</option>
                <option v-for="c in catalog.categories" :key="c.id" :value="c.id">
                  {{ c.name }}{{ c.enabled ? '' : '（已停用）' }}
                </option>
              </select></label
            >
          </div>
          <div class="form-pair">
            <label class="field"
              >商品规格<input v-model.trim="product.unit" required maxlength="32" placeholder="如 500g / 盒"
            /></label>
            <label class="field"
              >产地<input v-model.trim="product.origin" required maxlength="40" placeholder="如 江西赣州"
            /></label>
          </div>
          <div class="form-pair">
            <label class="field"
              >售价（元）<input
                v-model="price"
                type="number"
                min="0.01"
                step="0.01"
                max="99999.99"
                required
                placeholder="0.00"
            /></label>
            <label class="field"
              >划线价（元）<input
                v-model="listPrice"
                type="number"
                min="0.01"
                step="0.01"
                max="99999.99"
                placeholder="选填"
            /></label>
          </div>
          <div class="form-pair">
            <label class="field"
              >可售库存<input
                v-model.number="product.stock"
                type="number"
                step="1"
                min="0"
                max="999999"
                required
            /></label>
            <label class="field"
              >商品标签<input v-model.trim="product.badge" maxlength="10" placeholder="选填，如 时令"
            /></label>
          </div>
          <label
            >商品描述<textarea
              v-model.trim="product.description"
              required
              rows="3"
              maxlength="500"
              placeholder="介绍口味、商品特点或使用方式"
            ></textarea>
          </label>
          <div class="line option-row">
            <label class="check"><input type="checkbox" v-model="product.onSale" />上架销售</label>
            <label class="check"><input type="checkbox" v-model="product.featured" />首页精选</label>
          </div>
        </template>
        <template v-if="category">
          <ImageField v-model="category.icon" category @pending="uploading = $event" />
          <label
            >分类名称<input
              v-model.trim="category.name"
              required
              data-focus
              maxlength="20"
              placeholder="请输入分类名称"
          /></label>
          <label
            >显示顺序<input
              v-model.number="category.sortNo"
              type="number"
              min="0"
              max="9999"
              step="1"
              required
          /></label>
          <label class="check"><input type="checkbox" v-model="category.enabled" />启用分类</label>
        </template>
        <p class="form-error" v-if="error">{{ error }}</p>
        <div class="actions">
          <button type="button" class="btn" @click="close">取消</button>
          <button type="submit" class="btn primary" :disabled="busy.has('inventory') || uploading">
            保存{{ product ? '商品' : '分类' }}
          </button>
        </div>
      </form>
    </Modal>
  </section>
</template>
