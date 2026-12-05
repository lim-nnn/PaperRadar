<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { api } from './api'

defineEmits(['open'])
const result = ref(null)
const busy = ref(false)
const error = ref('')
const controller = new AbortController()

async function load() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    result.value = await api.recommendations(controller.signal)
  } catch (e) {
    if (!controller.signal.aborted) error.value = e.message
  } finally { busy.value = false }
}

onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="panel recommendations" aria-labelledby="recommendation-heading">
    <div class="section-head"><div><h3 id="recommendation-heading">个性化推荐</h3><p>根据已保存的兴趣对本地收录的论文排序。</p></div>
      <el-button plain :loading="busy" @click="load">{{ result ? '更新推荐' : '获取推荐' }}</el-button>
    </div>
    <p v-if="busy" role="status">正在匹配论文，首次加载语义模型可能需要较长时间。</p>
    <p v-if="error" class="errors" role="alert">{{ error }}</p>
    <template v-if="result">
      <p class="recommendation-mode">{{ result.mode === 'semantic' ? 'BGE 语义匹配' : '关键词匹配' }}</p>
      <ul v-if="result.items.length">
        <li v-for="paper in result.items" :key="paper.id">
          <a :href="`#paper/${paper.id}`" @click="$emit('open', $event, paper.id)">{{ paper.title }}</a>
        </li>
      </ul>
      <p v-else>暂无推荐。可先保存兴趣并检索论文。</p>
    </template>
  </section>
</template>

<style scoped>
.recommendations ul { padding-left: 20px; display: grid; gap: 8px; }
.recommendations a { color: #2156a8; line-height: 1.55; }
.recommendation-mode { font-size: 13px; color: #52627b; }
</style>
