<script setup lang="ts">
import { computed, ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { Eye, EyeOff, Store, ArrowLeft } from 'lucide-vue-next'
import Modal from './Modal.vue'
import Logo from './Logo.vue'
import { api, session, notify } from '../http'
import { loginOpen, authenticated } from '../store'
import type { Session } from '../types'

const props = defineProps<{ admin?: boolean }>()
const router = useRouter()
const register = ref(false)
const show = ref(false)
const form = reactive({ username: '', password: '', nickname: '' })
const pending = ref(false)
const error = ref('')
const demoUser = computed(() =>
  props.admin ? { username: 'admin', password: 'Qinghe@2026' } : { username: 'demo', password: 'Fresh@2026' }
)
function switchMode() {
  register.value = !register.value
  error.value = ''
  form.password = ''
  show.value = false
}
async function login(quick = false) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    const body = quick
      ? demoUser.value
      : { ...form, username: form.username.trim(), nickname: form.nickname.trim() }
    const next = await api<Session>(
      register.value ? '/auth/register' : '/auth/login?admin=' + !!props.admin,
      'POST',
      body
    )
    if (props.admin) {
      session.value = next
      notify('已进入商家后台')
    } else await authenticated(next)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
</script>
<template>
  <component
    :is="admin ? 'section' : Modal"
    :title="admin ? '商家登录' : '登录青禾市集'"
    quiet
    custom="login-modal"
    @close="loginOpen = false"
  >
    <div class="login-panel">
      <Logo />
      <h2>{{ admin ? '商家登录' : register ? '注册新账号' : '欢迎回来' }}</h2>
      <p>
        {{
          admin
            ? '管理商品、订单与门店经营数据'
            : register
              ? '创建账号，保存购物车和收货地址'
              : '登录后即可下单并查看配送进度'
        }}
      </p>
      <form class="form-stack" @submit.prevent="login()">
        <label v-if="register"
          >昵称<input
            v-model="form.nickname"
            maxlength="24"
            placeholder="如何称呼你"
            required
            autocomplete="nickname"
        /></label>
        <label
          >账号<input
            v-model="form.username"
            required
            data-focus
            maxlength="24"
            :minlength="register ? 4 : 1"
            :placeholder="register ? '4 至 24 位字母、数字或下划线' : '请输入账号'"
            autocomplete="username"
        /></label>
        <label
          >密码
          <span class="pass-input">
            <input
              :type="show ? 'text' : 'password'"
              v-model="form.password"
              required
              :minlength="register ? 8 : 1"
              :maxlength="register ? 48 : 64"
              :placeholder="register ? '至少 8 位密码' : '请输入密码'"
              :autocomplete="register ? 'new-password' : 'current-password'"
            />
            <button
              type="button"
              class="icon"
              @click="show = !show"
              :aria-label="show ? '隐藏密码' : '显示密码'"
            >
              <EyeOff v-if="show" :size="18" /><Eye v-else :size="18" />
            </button>
          </span>
        </label>
        <p v-if="error" role="alert" class="form-error">{{ error }}</p>
        <button class="btn primary full" type="submit" :disabled="pending">
          {{ pending ? '正在验证…' : register ? '注册并登录' : admin ? '进入商家后台' : '登录' }}
        </button>
        <button
          v-if="session.demo && !register"
          class="btn tinted full"
          type="button"
          @click="login(true)"
          :disabled="pending"
        >
          {{ admin ? '使用演示店长账号' : '使用演示账号体验' }}
        </button>
      </form>
      <div class="login-foot" v-if="!admin">
        <button class="link" @click="switchMode">{{ register ? '已有账号？去登录' : '注册账号' }}</button>
        <a class="link subtle" href="#/admin" target="_blank" rel="noopener"><Store :size="15" />商家后台</a>
      </div>
      <div class="login-foot" v-else>
        <button class="link subtle" @click="router.push('/')"><ArrowLeft :size="16" />返回商城</button>
      </div>
    </div>
  </component>
</template>
