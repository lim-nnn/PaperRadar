<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { api } from './api'

const props = defineProps({paperId: String, hasAbstract: Boolean, configured: Boolean})
const sections = {
  summary: '论文概述', background: '研究背景', method: '技术方法',
  innovation: '核心创新', results: '实验结果', limitations: '研究局限'
}
const analysis = ref(null)
const loading = ref(false)
const error = ref('')
const controller = new AbortController()

async function load(generate = false) {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const result = generate
      ? await api.analyze(props.paperId, controller.signal)
      : await api.getAnalysis(props.paperId, controller.signal)
    analysis.value = result.analysis
  } catch (e) {
    if (!controller.signal.aborted) error.value = e.message
  } finally { loading.value = false }
}

onMounted(() => load())
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="analysis-panel" aria-labelledby="analysis-heading">
    <div class="section-head">
      <div><h3 id="analysis-heading">AI 论文解读</h3><p>依据这篇论文的标题和摘要，实验细节请核对原文。</p></div>
      <el-button type="primary" plain :disabled="!configured || !hasAbstract" :loading="loading" @click="load(true)">{{ analysis ? '重新解读' : '生成解读' }}</el-button>
    </div>
    <p v-if="!hasAbstract">题录暂无摘要。</p>
    <p v-else-if="!configured && !analysis">配置 DeepSeek 后可生成解读。</p>
    <p v-if="error" class="errors" role="alert">{{ error }}</p>
    <template v-if="analysis">
      <p class="model">{{ analysis.model }}</p>
      <dl class="analysis-grid">
        <div v-for="(label, key) in sections" :key="key"><dt>{{ label }}</dt><dd>{{ analysis[key] || '摘要未说明' }}</dd></div>
      </dl>
    </template>
  </section>
</template>

<style scoped>
.analysis-panel { border-top: 1px solid #e4eaf4; margin-top: 26px; padding-top: 18px; }
.model { font-size: 12px; color: #52627b; }
.analysis-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr)); gap: 12px; }
.analysis-grid div { background: #f5f7fb; padding: 14px; border-radius: 8px; }
.analysis-grid dt { font-weight: 700; margin-bottom: 6px; }
.analysis-grid dd { margin: 0; line-height: 1.65; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
