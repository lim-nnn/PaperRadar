<script setup>
import { ref, watch } from 'vue'
import { api } from './api'

const props = defineProps({favorite: {type: Object, required: true}})
const emit = defineEmits(['saved'])
const status = ref('unread')
const note = ref('')
const saving = ref(false)
const message = ref('')
const failed = ref(false)
watch(() => props.favorite, favorite => {
  status.value = favorite.reading_status || 'unread'
  note.value = favorite.favorite_note || ''
}, {immediate: true})

async function save() {
  saving.value = true
  message.value = ''
  failed.value = false
  try {
    const updated = await api.updateFavorite(props.favorite.id, {status: status.value, note: note.value})
    emit('saved', updated)
    message.value = '已保存'
  } catch (e) {
    failed.value = true
    message.value = e.message
  } finally { saving.value = false }
}
</script>

<template>
  <form class="favorite-notes" @submit.prevent="save">
    <label>阅读状态
      <select v-model="status" :disabled="saving">
        <option value="unread">未读</option><option value="reading">阅读中</option><option value="read">已读</option>
      </select>
    </label>
    <label>阅读笔记<textarea v-model="note" :disabled="saving" rows="3" maxlength="5000"/></label>
    <el-button native-type="submit" size="small" :loading="saving">保存笔记</el-button>
    <span v-if="message" :role="failed ? 'alert' : 'status'">{{ message }}</span>
  </form>
</template>

<style scoped>
.favorite-notes { border-top: 1px solid #e4eaf4; margin-top: 18px; padding-top: 12px; color: #394862; }
.favorite-notes label { color: inherit; display: block; font-size: 13px; font-weight: 600; margin: 0 0 10px; }
.favorite-notes textarea, .favorite-notes select { display: block; width: 100%; padding: 7px; border: 1px solid #c9d4e4; border-radius: 5px; font: inherit; margin-top: 5px; }
.favorite-notes textarea { resize: vertical; }
.favorite-notes span { margin-left: 10px; font-size: 13px; }
</style>
