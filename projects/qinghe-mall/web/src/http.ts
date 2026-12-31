import { ref } from 'vue'
import type { Session, Status } from './types'

export const session = ref<Session>({
  csrf: '',
  customer: null,
  operator: null,
  demo: false,
  asyncOrders: false,
})
export const toast = ref({ message: '', type: 'ok' as 'ok' | 'error' | 'info', key: 0 })
let toastTimer = 0
export function notify(message: string, type: 'ok' | 'error' | 'info' = 'ok') {
  window.clearTimeout(toastTimer)
  toast.value = { message, type, key: toast.value.key + 1 }
  toastTimer = window.setTimeout(
    () => {
      toast.value.message = ''
    },
    type === 'error' ? 4400 : 2700
  )
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number
  ) {
    super(message)
  }
}

export async function api<T = void>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (method !== 'GET') headers['X-CSRF-Token'] = session.value.csrf
  if (body !== undefined && !(body instanceof FormData)) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method,
      headers,
      body: body instanceof FormData ? body : JSON.stringify(body),
      credentials: 'same-origin',
      signal: AbortSignal.timeout(15000),
    })
  } catch {
    throw new ApiError('连接中断，请检查网络后重试', 0)
  }
  const text = await response.text()
  let data
  try {
    data = text ? JSON.parse(text) : undefined
  } catch {
    throw new ApiError('服务响应异常，请刷新重试', response.status)
  }
  if (!response.ok) {
    if (response.status === 401) {
      if (path.startsWith('/admin/')) session.value.operator = null
      else session.value.customer = null
    }
    throw new ApiError(data?.message || '请求失败，请稍后重试', response.status)
  }
  return data
}

export const money = (v: number) => (v / 100).toFixed(2)
export const brief = (v: number) =>
  money(v)
    .replace(/\.00$/, '')
    .replace(/(\.\d)0$/, '$1')
export const dateTime = (s?: string) => (s ? s.slice(0, 16).replace('T', ' ') : '—')
export const statusName: Record<Status, string> = {
  UNPAID: '待付款',
  PAID: '待接单',
  PACKING: '备货中',
  SHIPPED: '配送中',
  COMPLETED: '已完成',
  CANCELLED: '已取消',
}
export const statusList = Object.keys(statusName) as Status[]
export function handleError(e: unknown) {
  notify(e instanceof Error ? e.message : '操作失败，请稍后重试', 'error')
}
