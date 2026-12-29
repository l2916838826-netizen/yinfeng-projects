import { computed, ref, reactive } from 'vue'
import { api, handleError, notify, session } from './http'
import type { Address, Basket, Catalog, Line, Product, Session } from './types'

const empty = (): Basket => ({ cart: [], favorites: [], addresses: [] })
export const basket = ref<Basket>(empty())
export const catalog = ref<Catalog>({
  categories: [],
  products: [],
  open: true,
  freeShipping: 5900,
  shippingFee: 600,
  paymentMinutes: 15,
})
export const productById = computed(() => new Map(catalog.value.products.map((p) => [p.id, p])))
export const cartCount = computed(() => basket.value.cart.reduce((n, l) => n + l.quantity, 0))
export const inCart = (pid: number) => basket.value.cart.find((l) => l.productId === pid)?.quantity || 0
export const liked = (pid: number) => basket.value.favorites.includes(pid)
export const cartOpen = ref(false)
export const loginOpen = ref(false)
export const selected = ref<number[]>([])
export const viewing = ref<number | null>(null)
export const detail = computed(() => (viewing.value ? productById.value.get(viewing.value) : undefined))
export const editAddress = ref<Address | null>(null)
export const accountOpen = ref(false)
export const passwordOpen = ref(false)
export const busy = reactive(new Set<string>())
export const orderPreview = ref<{ items: Line[]; fromCart: boolean; token: string } | null>(null)
export const cartLines = computed(() =>
  basket.value.cart.map((l) => ({ ...l, product: productById.value.get(l.productId) }))
)
export const validLines = computed(() =>
  cartLines.value.filter((l) => l.product && l.product.stock >= l.quantity)
)
export const chosen = computed(() => validLines.value.filter((l) => selected.value.includes(l.productId)))
export const selectedTotal = computed(() =>
  chosen.value.reduce((n, l) => n + l.product!.price * l.quantity, 0)
)
export const fee = (amount: number) =>
  amount === 0 || amount >= catalog.value.freeShipping ? 0 : catalog.value.shippingFee
type Callback = () => void | Promise<void>
let afterLogin: Callback | undefined
export function requireLogin(action?: Callback) {
  if (session.value.customer) {
    if (action) void action()
    return
  }
  afterLogin = action
  loginOpen.value = true
}

const guestKey = 'qinghe.guest.v1'
function guest(): Basket {
  try {
    const saved = JSON.parse(localStorage.getItem(guestKey) || '{}')
    if (Array.isArray(saved.cart) && Array.isArray(saved.favorites))
      return { cart: saved.cart, favorites: saved.favorites, addresses: [] }
  } catch {
    /* 浏览器可能禁用了持久存储 */
  }
  return empty()
}
function persistGuest() {
  try {
    localStorage.setItem(
      guestKey,
      JSON.stringify({ cart: basket.value.cart, favorites: basket.value.favorites })
    )
  } catch {
    notify('浏览器限制了本地存储，刷新后可能丢失购物车', 'info')
  }
}

export async function refreshCatalog() {
  catalog.value = await api<Catalog>('/public/catalog')
}
export async function refreshBasket() {
  basket.value = session.value.customer ? await api<Basket>('/me/basket') : guest()
}
export async function initialize() {
  const [s] = await Promise.all([api<Session>('/auth/session'), refreshCatalog()])
  session.value = s
  await refreshBasket()
  selected.value = validLines.value.map((l) => l.productId)
}

export async function authenticated(s: Session) {
  session.value = s
  const local = guest()
  if (local.cart.length || local.favorites.length) {
    basket.value = await api<Basket>('/me/merge', 'POST', { cart: local.cart, favorites: local.favorites })
    try {
      localStorage.removeItem(guestKey)
    } catch {
      /* 无持久存储 */
    }
  } else await refreshBasket()
  selected.value = validLines.value.map((l) => l.productId)
  loginOpen.value = false
  const action = afterLogin
  afterLogin = undefined
  notify('欢迎，' + s.customer?.nickname)
  await action?.()
}
export async function logout(admin = false) {
  session.value = await api<Session>('/auth/logout?admin=' + admin, 'POST')
  if (!admin) {
    basket.value = guest()
    selected.value = basket.value.cart.map((l) => l.productId)
    orderPreview.value = null
    accountOpen.value = false
    cartOpen.value = false
  }
  notify('已退出登录', 'info')
}

let mutation = Promise.resolve()
export function serialize(task: () => Promise<void>) {
  const pending = mutation.then(task)
  mutation = pending.catch(() => {})
  return pending
}

export function quantity(pid: number, amount: number, relative = false) {
  return serialize(async () => {
    const qty = relative ? inCart(pid) + amount : amount
    const product = productById.value.get(pid)
    if (qty < 0 || qty > 99 || (qty > 0 && (!product || qty > product.stock))) {
      notify('已达到可购数量上限', 'info')
      return
    }
    if (session.value.customer) basket.value = await api<Basket>('/me/cart/' + pid, 'PUT', { quantity: qty })
    else {
      const idx = basket.value.cart.findIndex((l) => l.productId === pid)
      if (!qty && idx !== -1) basket.value.cart.splice(idx, 1)
      else if (qty && idx !== -1) basket.value.cart[idx].quantity = qty
      else if (qty) basket.value.cart.push({ productId: pid, quantity: qty })
      persistGuest()
    }
    if (!qty) selected.value = selected.value.filter((id) => id !== pid)
    else if (!selected.value.includes(pid)) selected.value.push(pid)
  })
}

export async function addToCart(p: Product, count = 1) {
  if (!catalog.value.open) return notify('商家正在休息，暂不能加购', 'info')
  if (inCart(p.id) + count > Math.min(99, p.stock)) return notify('已达到可购数量上限', 'info')
  const old = inCart(p.id)
  await quantity(p.id, count, true)
  if (inCart(p.id) > old) notify('已加入购物车')
}

export function favorite(id: number) {
  return serialize(async () => {
    const enabled = !liked(id)
    if (session.value.customer) basket.value = await api<Basket>('/me/favorites/' + id, 'PUT', { enabled })
    else {
      if (enabled) basket.value.favorites.unshift(id)
      else basket.value.favorites = basket.value.favorites.filter((x) => x !== id)
      persistGuest()
    }
    notify(enabled ? '已加入我的收藏' : '已取消收藏', enabled ? 'ok' : 'info')
  })
}

export function preview(items: Line[], fromCart: boolean) {
  orderPreview.value = { items, fromCart, token: crypto.randomUUID() }
  viewing.value = null
  cartOpen.value = false
}

export function newAddress() {
  editAddress.value = {
    id: 0,
    recipient: '',
    phone: '',
    area: '',
    detail: '',
    isDefault: !basket.value.addresses.length,
  }
}

export const dialog = ref<{ title: string; body: string; action: string; danger: boolean } | null>(null)
let resolveDialog: ((yes: boolean) => void) | undefined
export function ask(title: string, body: string, action = '确认', danger = false) {
  dialog.value = { title, body, action, danger }
  return new Promise<boolean>((resolve) => {
    resolveDialog = resolve
  })
}
export function decide(ok: boolean) {
  dialog.value = null
  resolveDialog?.(ok)
  resolveDialog = undefined
}

export async function run(key: string, work: Callback) {
  if (busy.has(key)) return
  busy.add(key)
  try {
    await work()
  } catch (err) {
    handleError(err)
  } finally {
    busy.delete(key)
  }
}
