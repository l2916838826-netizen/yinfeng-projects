<script setup lang="ts">
import { ref } from 'vue'
import { Upload, Image as ImageIcon } from 'lucide-vue-next'
import { api, notify, handleError } from '../http'
const props = defineProps<{ category?: boolean }>()
const value = defineModel<string>({ required: true })
const emit = defineEmits<{ pending: [flag: boolean] }>()
const uploading = ref(false)
const gallery = ref(false)
function chooseImage(n: number) {
  value.value = '/images/' + (props.category ? 'c' : 'p') + n + '.webp'
  gallery.value = false
}
async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (file.size > 4194304) return notify('请选择不超过 4 MB 的图片', 'error')
  const data = new FormData()
  data.set('file', file)
  uploading.value = true
  emit('pending', true)
  try {
    const result = await api<{ image: string }>('/admin/images', 'POST', data)
    value.value = result.image
    gallery.value = false
    notify('图片已上传')
  } catch (e) {
    handleError(e)
  } finally {
    uploading.value = false
    emit('pending', false)
  }
}
</script>
<template>
  <div class="photo-picker">
    <div class="line">
      <img v-if="value" class="upload-preview" :src="value" alt="当前图片" />
      <div v-else class="upload-preview"><ImageIcon :size="24" /></div>
      <div>
        <div class="line">
          <label class="btn compact"
            ><Upload :size="14" />{{ uploading ? '上传中…' : '上传图片' }}
            <input type="file" accept="image/jpeg,image/png" hidden @change="upload" :disabled="uploading"
          /></label>
          <button class="btn compact" type="button" @click="gallery = !gallery">
            {{ gallery ? '收起图库' : '选择图库' }}
          </button>
        </div>
        <small>JPG 或 PNG，最大 4 MB</small>
      </div>
    </div>
    <div v-if="gallery" class="gallery">
      <button v-for="n in props.category ? 9 : 36" :key="n" type="button" @click="chooseImage(n)">
        <img :src="'/images/' + (props.category ? 'c' : 'p') + n + '.webp'" :alt="'图库图片' + n" />
      </button>
    </div>
  </div>
</template>
