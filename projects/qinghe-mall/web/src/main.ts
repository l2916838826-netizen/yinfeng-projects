import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Shop from './shop/Shop.vue'
import './styles/base.css'
import './styles/shop.css'
import { handleError } from './http'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'home', component: Shop },
    { path: '/products', name: 'products', component: Shop },
    { path: '/favorites', name: 'favorites', component: Shop },
    { path: '/orders', name: 'orders', component: () => import('./shop/Orders.vue') },
    { path: '/checkout', name: 'checkout', component: () => import('./shop/Checkout.vue') },
    { path: '/account', name: 'account', component: () => import('./shop/Account.vue') },
    { path: '/admin/:tab?', name: 'admin', component: () => import('./admin/Admin.vue') },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(_, __, saved) {
    return saved || { left: 0, top: 0 }
  },
})
router.afterEach((to) => {
  const titles: Record<string, string> = {
    products: '全部商品',
    favorites: '我的收藏',
    orders: '我的订单',
    checkout: '确认订单',
    account: '个人中心',
    admin: '商家后台',
  }
  document.title = titles[String(to.name)] ? titles[String(to.name)] + ' · 青禾市集' : '青禾市集 · 新鲜到家'
})
const app = createApp(App)
app.config.errorHandler = handleError
app.use(router).mount('#app')
