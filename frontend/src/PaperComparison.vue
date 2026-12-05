<script setup>
import { ref, watch } from 'vue'
import { api } from './api'

const props = defineProps({favorites: Array, configured: Boolean})
const selected = ref([])
const result = ref(null)
const error = ref('')
const busy = ref(false)
const fields = {question: '研究问题', method: '核心方法', innovation: '创新点', datasets: '实验数据集', limitations: '局限性'}

watch(() => props.favorites.map(paper => paper.id).join(','), () => {
  selected.value = selected.value.filter(id => props.favorites.some(paper => paper.id === id))
})
watch(selected, () => { result.value = null; error.value = '' })

async function compare() {
  const ids = [...selected.value]
  if (busy.value || ids.length < 2 || ids.length > 3) return
  result.value = null
  error.value = ''
  busy.value = true
  try {
    const next = await api.compare(ids)
    if (ids.join() === selected.value.join()) result.value = next
  } catch (e) {
    if (ids.join() === selected.value.join()) error.value = e.message
  } finally { busy.value = false }
}
</script>

<template>
  <section class="panel comparison">
    <div class="section-head"><div><h3>论文对比</h3><p>选择 2 至 3 篇有摘要的收藏论文。</p></div>
      <el-button type="primary" :disabled="!configured || selected.length < 2" :loading="busy" @click="compare">生成对比</el-button>
    </div>
    <el-select v-model="selected" multiple filterable :multiple-limit="3" :disabled="busy"
      aria-label="选择对比论文" placeholder="选择对比论文">
      <el-option v-for="paper in favorites" :key="paper.id" :value="paper.id" :label="paper.title" :disabled="!paper.abstract?.trim()"/>
    </el-select>
    <p v-if="!configured">配置 DeepSeek 后可进行对比。</p>
    <p v-if="error" class="errors" role="alert">{{ error }}</p>
    <template v-if="result">
      <div class="table-scroll" tabindex="0" aria-label="对比结果可横向滚动">
        <table>
          <caption>论文摘要对比 · {{ result.model }}</caption>
          <thead><tr><th scope="col">项目</th><th v-for="paper in result.papers" :key="paper.id" scope="col">{{ paper.title }}</th></tr></thead>
          <tbody><tr v-for="(label, key) in fields" :key="key"><th scope="row">{{ label }}</th><td v-for="paper in result.papers" :key="paper.id">{{ paper[key] }}</td></tr></tbody>
        </table>
      </div>
      <h4>异同总结</h4><p class="synthesis">{{ result.synthesis }}</p>
    </template>
  </section>
</template>

<style scoped>
.comparison .el-select { width: 100%; margin-top: 12px; }
.table-scroll { overflow-x: auto; margin-top: 16px; }
table { width: 100%; min-width: 540px; border-collapse: collapse; text-align: left; }
caption { text-align: left; padding-bottom: 8px; }
th, td { padding: 10px; border: 1px solid #e4eaf4; vertical-align: top; white-space: pre-wrap; overflow-wrap: anywhere; }
th { background: #f5f7fb; }
th:first-child { min-width: 90px; }
.synthesis { white-space: pre-wrap; line-height: 1.65; }
</style>
