export interface User {
  id: number
  username: string
  nickname: string
  userRole: 'CUSTOMER' | 'ADMIN' | 'STAFF'
  enabled: boolean
  createdAt: string
}
export interface Session {
  csrf: string
  customer: User | null
  operator: User | null
  demo: boolean
  asyncOrders: boolean
}
export interface Category {
  id: number
  name: string
  icon: string
  sortNo: number
  enabled: boolean
}
export interface Product {
  id: number
  categoryId: number
  categoryName: string
  name: string
  description: string
  unit: string
  origin: string
  image: string
  price: number
  listPrice: number
  stock: number
  badge: string
  featured: boolean
  onSale: boolean
  available: boolean
  version: number
  sold: number
  createdAt: string
}
export interface Catalog {
  products: Product[]
  categories: Category[]
  open: boolean
  freeShipping: number
  shippingFee: number
  paymentMinutes: number
}
export interface Address {
  id: number
  recipient: string
  phone: string
  area: string
  detail: string
  isDefault: boolean
}
export interface Line {
  productId: number
  quantity: number
}
export interface Basket {
  cart: Line[]
  favorites: number[]
  addresses: Address[]
}
export type Status = 'UNPAID' | 'PAID' | 'PACKING' | 'SHIPPED' | 'COMPLETED' | 'CANCELLED'
export interface Order {
  id: number
  orderNo: string
  userId: number
  status: Status
  recipient: string
  phone: string
  address: string
  remark: string
  subtotal: number
  shipping: number
  total: number
  createdAt: string
  expiresAt: string
  paidAt?: string
  shippedAt?: string
  finishedAt?: string
  cancelledAt?: string
  remindedAt?: string
  cancelReason?: string
}
export interface OrderItem extends Line {
  name: string
  image: string
  unit: string
  price: number
}
export interface OrderEvent {
  id: number
  status: Status
  message: string
  createdAt: string
}
export interface OrderView {
  order: Order
  items: OrderItem[]
  events: OrderEvent[]
}
export interface OrderReceipt {
  requestId: string
  state: 'PENDING' | 'SUCCEEDED' | 'FAILED'
  orderNo?: string
  reason?: string
  createdAt: string
  deadline: string
}
export interface OrderPage {
  total: number
  size: number
  page: number
  orders: OrderView[]
}
export interface Report {
  summary: {
    pending: number
    packing: number
    shipping: number
    lowStock: number
    products: number
    customers: number
  }
  days: { date: string; orders: number; paid: number; revenue: number; newUsers: number }[]
  top: { productId: number; name: string; image: string; quantity: number; revenue: number }[]
}
