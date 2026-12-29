<script setup lang="ts">
import { ref, computed, onMounted, watch, reactive } from 'vue'
import { Search, UserPlus, RefreshCw } from 'lucide-vue-next'
import { api, dateTime, notify } from '../http'
import { ask, run, busy } from '../store'
import type { User } from '../types'
import Modal from '../components/Modal.vue'
import Pager from '../components/Pager.vue'
import Empty from '../components/Empty.vue'

const users = ref<User[]>([])
const role = ref('CUSTOMER')
const query = ref('')
const open = ref(false)
const page = ref(1),
  size = 12
const staff = reactive({ username: '', nickname: '', password: '' })
const rows = computed(() =>
  users.value.filter(
    (u) =>
      u.userRole === role.value &&
      (u.username + u.nickname).toLowerCase().includes(query.value.trim().toLowerCase())
  )
)
watch([role, query], () => (page.value = 1))
async function load() {
  users.value = await api<User[]>('/admin/members')
}
onMounted(load)
function add() {
  Object.assign(staff, { username: '', nickname: '', password: '' })
  open.value = true
}
function save() {
  run('staff', async () => {
    await api('/admin/staff', 'POST', staff)
    open.value = false
    staff.password = ''
    role.value = 'STAFF'
    query.value = ''
    await load()
    notify('店员账号已创建')
  })
}
async function toggle(user: User) {
  if (
    !(await ask(
      user.enabled ? '停用账号' : '启用账号',
      user.enabled
        ? '停用后，' + user.nickname + ' 将无法继续使用该账号。'
        : '确认恢复 ' + user.nickname + ' 的登录权限吗？',
      user.enabled ? '停用' : '启用',
      user.enabled
    ))
  )
    return
  await api('/admin/members/' + user.id, 'PUT', { enabled: !user.enabled })
  notify(user.enabled ? '已停用' : '已启用')
  await load()
}
</script>
<template>
  <section>
    <div class="admin-bar inventory-bar">
      <div class="line toolbar">
        <div class="tab-strip">
          <button :class="{ active: role === 'CUSTOMER' }" @click="role = 'CUSTOMER'">顾客账号</button>
          <button :class="{ active: role === 'STAFF' }" @click="role = 'STAFF'">店员账号</button>
        </div>
        <div class="filter-search">
          <Search :size="16" /><input v-model="query" type="search" placeholder="搜索账号、昵称" />
        </div>
      </div>
      <div class="line">
        <button class="icon" aria-label="刷新账号" @click="load"><RefreshCw :size="16" /></button>
        <button class="btn primary" @click="add"><UserPlus :size="16" />新增店员</button>
      </div>
    </div>
    <div class="panel table-panel" v-if="rows.length">
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>昵称</th>
              <th>登录账号</th>
              <th>角色</th>
              <th>创建时间</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in rows.slice((page - 1) * size, page * size)" :key="u.id">
              <td>
                <div class="line">
                  <span class="avatar">{{ u.nickname.slice(0, 1) }}</span
                  ><b>{{ u.nickname }}</b>
                </div>
              </td>
              <td>{{ u.username }}</td>
              <td>{{ role === 'CUSTOMER' ? '顾客' : '店员' }}</td>
              <td>{{ dateTime(u.createdAt) }}</td>
              <td>
                <span class="tag" :class="{ off: !u.enabled }">{{ u.enabled ? '正常' : '已停用' }}</span>
              </td>
              <td>
                <button class="link" :class="{ 'text-danger': u.enabled }" @click="toggle(u)">
                  {{ u.enabled ? '停用' : '启用' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Pager :total="rows.length" :size="size" :page="page" @go="page = $event" />
    </div>
    <Empty v-else :title="query ? '没有匹配的记录' : '暂无账号'" />
    <Modal title="新增店员" v-if="open" @close="open = false">
      <form class="pad form-stack" @submit.prevent="save">
        <p class="muted">店员可以管理商品、分类和订单，查看经营报表。账号与营业状态由店长管理。</p>
        <label
          >店员名称<input v-model.trim="staff.nickname" data-focus required maxlength="24" autocomplete="off"
        /></label>
        <label
          >登录账号<input
            v-model.trim="staff.username"
            required
            placeholder="4 至 24 位字母、数字或下划线"
            pattern="[A-Za-z0-9_]{4,24}"
            autocomplete="off"
        /></label>
        <label
          >初始密码<input
            type="password"
            v-model="staff.password"
            autocomplete="new-password"
            required
            minlength="8"
            maxlength="48"
            placeholder="至少 8 位"
        /></label>
        <div class="actions">
          <button class="btn" type="button" @click="open = false">取消</button>
          <button class="btn primary" :disabled="busy.has('staff')">创建账号</button>
        </div>
      </form>
    </Modal>
  </section>
</template>
