<script setup lang="ts">
import { reactive } from 'vue'
import Modal from '../components/Modal.vue'
import type { Address } from '../types'
import { api, notify } from '../http'
import { editAddress, refreshBasket, run, busy } from '../store'
const props = defineProps<{ address: Address }>()
const form = reactive({ ...props.address })
function save() {
  run('address', async () => {
    const edited = await api<Address>(
      '/me/addresses' + (form.id ? '/' + form.id : ''),
      form.id ? 'PUT' : 'POST',
      form
    )
    await refreshBasket()
    editAddress.value = null
    window.dispatchEvent(new CustomEvent('address-saved', { detail: edited.id }))
    notify('收货地址已保存')
  })
}
</script>
<template>
  <Modal :title="form.id ? '编辑收货地址' : '新增收货地址'" @close="editAddress = null">
    <form class="form-stack pad" @submit.prevent="save">
      <label
        >收货人<input
          v-model.trim="form.recipient"
          required
          maxlength="32"
          placeholder="姓名"
          data-focus
          autocomplete="name"
      /></label>
      <label
        >手机号码<input
          v-model.trim="form.phone"
          type="tel"
          pattern="1[3-9][0-9]{9}"
          required
          maxlength="11"
          placeholder="11 位手机号"
          autocomplete="tel"
      /></label>
      <label
        >所在地区<input
          v-model.trim="form.area"
          required
          maxlength="80"
          placeholder="省、市、区 / 县"
          autocomplete="address-level2"
      /></label>
      <label
        >详细地址<input
          v-model.trim="form.detail"
          maxlength="120"
          required
          placeholder="街道、小区、楼栋及门牌号"
          autocomplete="street-address"
      /></label>
      <label class="check"
        ><input type="checkbox" v-model="form.isDefault" :disabled="address.isDefault" />设为默认地址</label
      >
      <div class="actions">
        <button type="button" class="btn" @click="editAddress = null">取消</button>
        <button class="btn primary" :disabled="busy.has('address')">保存地址</button>
      </div>
    </form>
  </Modal>
</template>
