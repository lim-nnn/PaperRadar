<script setup>
import { computed, ref, watch } from 'vue'
import { api } from './api'
import PaperAnalysis from './PaperAnalysis.vue'
import FavoriteNotes from './FavoriteNotes.vue'

const props = defineProps({
  paperId: {type: String, required: true},
  favorites: {type: Array, required: true},
  extraSources: {type: Array, default: () => []},
  favoriteReady: Boolean,
  favoriteBusy: Boolean,
  aiConfigured: Boolean,
})
defineEmits(['back', 'favorite', 'favorite-saved'])

const paper = ref(null)
const error = ref('')
const loading = ref(false)
const attempt = ref(0)
const sourceLabels = {arxiv: 'arXiv', openalex: 'OpenAlex', cnki: '知网题录'}
const favorite = computed(() => props.favorites.find(item => item.id === paper.value?.id))

watch([() => props.paperId, attempt], async ([id], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  paper.value = null
  error.value = ''
  loading.value = true
  try {
    if (!/^\d{1,16}$/.test(id) || !Number.isSafeInteger(Number(id)) || Number(id) < 1) {
      throw new Error('论文不存在')
    }
    paper.value = await api.getPaper(id, controller.signal)
  } catch (e) {
    if (!controller.signal.aborted) error.value = e.message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, {immediate: true})
</script>

<template>
  <div class="detail">
    <button class="back" type="button" @click="$emit('back')">← 返回论文列表</button>
    <p v-if="loading" class="panel" role="status">正在加载论文详情…</p>
    <section v-else-if="error" class="panel" role="alert">
      <h2>无法打开论文</h2>
      <p>{{ error }}</p>
      <el-button v-if="error !== '论文不存在'" @click="attempt++">重试</el-button>
    </section>
    <article v-else-if="paper" class="panel reading">
      <div class="meta">
        <span v-for="source in new Set([paper.source, ...paper.sources, ...extraSources])"
          :key="source" :class="['source', source]">{{ sourceLabels[source] }}</span>
        <span v-if="paper.source === 'arxiv'" class="preprint">预印本</span>
      </div>
      <h2>{{ paper.title }}</h2>
      <p class="byline">{{ paper.authors.join(' · ') || '作者信息暂缺' }}</p>
      <dl class="paper-facts">
        <div><dt>发表日期</dt><dd>{{ paper.published_at || '日期未知' }}</dd></div>
        <div v-if="paper.venue"><dt>{{ paper.source === 'arxiv' ? 'arXiv 分类' : '期刊或会议' }}</dt><dd>{{ paper.venue }}</dd></div>
        <div v-if="paper.source !== 'cnki'"><dt>来源 ID</dt><dd>{{ paper.external_id }}</dd></div>
        <div v-if="paper.doi"><dt>DOI</dt><dd>{{ paper.doi }}</dd></div>
      </dl>
      <nav class="reading-actions" aria-label="论文阅读操作">
        <a v-if="paper.url" :href="paper.url" target="_blank" rel="noopener noreferrer">查看原文 ↗</a>
        <a v-if="paper.pdf_url" :href="paper.pdf_url" target="_blank" rel="noopener noreferrer">打开 PDF ↗</a>
        <el-button plain :disabled="!favoriteReady" :loading="favoriteBusy"
          @click="$emit('favorite', paper)">{{ favorite ? '★ 已收藏' : '☆ 收藏论文' }}</el-button>
      </nav>
      <p v-if="!paper.url && !paper.pdf_url" class="byline">这条题录暂无原文链接。</p>
      <section class="summary" aria-labelledby="abstract-heading">
        <h3 id="abstract-heading">摘要</h3>
        <p v-if="paper.abstract">{{ paper.abstract }}</p>
        <p v-else class="byline">{{ paper.url ? '这条题录暂无摘要，可前往原文查看。' : '这条题录暂无摘要。' }}</p>
      </section>
      <FavoriteNotes v-if="favorite" :favorite="favorite" @saved="$emit('favorite-saved', $event)"/>
      <PaperAnalysis :key="paper.id" :paper-id="paperId" :has-abstract="Boolean(paper.abstract?.trim())" :configured="aiConfigured"/>
    </article>
  </div>
</template>

<style scoped>
.detail { display: grid; gap: 16px; }
.back { justify-self: start; border: 0; padding: 8px 0; background: none; color: #2156a8; font: inherit; cursor: pointer; }
.reading { padding: clamp(20px, 5vw, 48px); }
.reading h2 { margin: 16px 0 10px; line-height: 1.3; font-size: clamp(24px, 4vw, 36px); overflow-wrap: anywhere; }
.byline { color: #52627b; line-height: 1.6; }
.preprint { color: #52627b; }
.paper-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr)); gap: 16px; margin: 24px 0; }
.paper-facts dt { color: #52627b; font-size: 13px; margin-bottom: 5px; }
.paper-facts dd { margin: 0; overflow-wrap: anywhere; }
.reading-actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.reading-actions a { border: 1px solid #bfd3f0; border-radius: 6px; padding: 6px 12px; color: #2156a8; text-decoration: none; }
.reading-actions a:hover { text-decoration: underline; }
.summary { border-top: 1px solid #e4eaf4; margin-top: 28px; padding-top: 18px; }
.summary p { max-width: 76ch; line-height: 1.8; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
