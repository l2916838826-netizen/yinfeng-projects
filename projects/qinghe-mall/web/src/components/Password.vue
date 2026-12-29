<script setup lang="ts">
import { reactive, ref } from 'vue'
import Modal from './Modal.vue'
import { api, notify } from '../http'
import { passwordOpen, busy, run } from '../store'
const props = defineProps<{ admin: boolean }>()
const form = reactive({ currentPassword: '', newPassword: '' })
const confirm = ref('')
function save() {
  if (confirm.value !== form.newPassword) return notify('两次输入的新密码不一致', 'error')
  run('password', async () => {
    await api((props.admin ? '/admin' : '/me') + '/password', 'PUT', form)
    passwordOpen.value = false
    notify('密码已更新')
  })
}
</script>
<template>
  <Modal title="修改密码" @close="passwordOpen = false">
    <form class="pad form-stack" @submit.prevent="save">
      <label
        >当前密码<input
          required
          v-model="form.currentPassword"
          type="password"
          autocomplete="current-password"
          data-focus
      /></label>
      <label
        >新密码<input
          required
          v-model="form.newPassword"
          minlength="8"
          maxlength="48"
          type="password"
          autocomplete="new-password"
          placeholder="至少 8 位"
      /></label>
      <label
        >确认新密码<input required v-model="confirm" type="password" autocomplete="new-password"
      /></label>
      <button class="btn primary" :disabled="busy.has('password')">保存新密码</button>
    </form>
  </Modal>
</template>
