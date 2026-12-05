<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from './api'
import PaperDetail from './PaperDetail.vue'
import FavoriteNotes from './FavoriteNotes.vue'
import PaperComparison from './PaperComparison.vue'
import Recommendations from './Recommendations.vue'

const tab = ref('discover')
const query = ref('large language model')
const source = ref('all')
const loading = ref(false)
const initializing = ref(true)
const saving = ref(false)
const papers = ref([])
const favorites = ref([])
const favoriteReady = ref(false)
const favoriteBusyId = ref(null)
const libraryStatus = ref('all')
const recommendationVersion = ref(0)
const errors = ref([])
const searchError = ref('')
const mode = ref('interest')
const savedProfile = ref(null)
let searchVersion = 0
const online = ref(false)
const aiConfigured = ref(false)
const profile = ref({fields: [], keywords: [], date_range: '30d'})
const keywordInput = ref('')
const fields = ['自然语言处理 NLP','大语言模型 LLM','AI Agent','检索增强生成 RAG','计算机视觉 CV','机器学习 ML','信息安全','全同态加密 FHE']
const page = ref(1)
const pageSize = 10
const searchInfo = ref(null)
const showCnki = ref(false)
const importing = ref(false)
const importError = ref('')
const emptyRecord = () => ({title: '', authors: '', abstract: '', published_at: '', venue: '', doi: '', url: ''})
const cnki = ref(emptyRecord())
const sourceLabels = {arxiv: 'arXiv', openalex: 'OpenAlex', cnki: '知网题录'}
const dateLabels = {'7d':'最近 7 天', '30d':'最近 30 天', '90d':'最近 90 天', all:'不限时间'}
function paperIdFromHash() {
  const hash = window.location.hash
  return hash.startsWith('#paper/') ? hash.slice('#paper/'.length) : null
}
const paperId = ref(paperIdFromHash())
const detailHeading = ref(null)
const extraSources = computed(() =>
  papers.value.find(paper => String(paper.id) === paperId.value)?.sources || [])
let listScroll = 0
let listTitleLink = null
let discoveryStarted = false
const shownPapers = computed(() => tab.value === 'library' ? favorites.value.filter(paper =>
  libraryStatus.value === 'all' || (paper.reading_status || 'unread') === libraryStatus.value) :
  papers.value.slice((page.value - 1) * pageSize, page.value * pageSize))
const hasInterests = computed(() => Boolean(savedProfile.value &&
  [...savedProfile.value.fields, ...savedProfile.value.keywords].some(value => value.trim())))

async function init() {
  initializing.value = true
  try {
    const [health, p, fs, ai] = await Promise.allSettled([
      api.health(), api.getProfile(), api.getFavorites(), api.aiStatus()
    ])
    online.value = health.value?.status === 'ok'
    favorites.value = fs.value?.items || []
    favoriteReady.value = fs.status === 'fulfilled'
    aiConfigured.value = Boolean(ai.value?.configured)
    if (fs.status === 'rejected') ElMessage.error('无法加载我的论文库')
    if (p.status === 'rejected') {
      searchError.value = `无法加载研究兴趣：${p.reason.message}`
      return
    }
    profile.value = p.value
    savedProfile.value = structuredClone(p.value)
    if (paperId.value === null) void search(true)
  } finally {
    initializing.value = false
  }
}
async function saveProfile() {
  if (initializing.value || saving.value) return
  addKeyword()
  saving.value = true
  try {
    const saved = await api.saveProfile(profile.value)
    savedProfile.value = saved
    recommendationVersion.value++
    ElMessage.success('研究兴趣已保存')
    void search(true)
  }
  catch (e) { ElMessage.error(e.message) }
  finally { saving.value = false }
}
function addKeyword() {
  const value = keywordInput.value.trim()
  if (value && !profile.value.keywords.includes(value)) profile.value.keywords.push(value)
  keywordInput.value = ''
}
async function search(byInterest = false) {
  if (initializing.value && !byInterest) return
  const keyword = byInterest ? '' : query.value.trim()
  if (!byInterest && !keyword) return ElMessage.warning('请输入检索关键词')
  discoveryStarted = true
  const version = ++searchVersion
  mode.value = byInterest ? 'interest' : 'manual'
  searchError.value = ''
  errors.value = []
  searchInfo.value = null
  papers.value = []
  page.value = 1
  loading.value = false
  if (byInterest && !hasInterests.value) return
  loading.value = true
  try {
    const result = await api.search({
      query: keyword, source: byInterest ? 'all' : source.value,
      ...(byInterest ? {} : {date_range: profile.value.date_range}), limit: 50
    })
    if (version !== searchVersion) return
    papers.value = result.items
    errors.value = result.errors
    searchInfo.value = result
  } catch (e) {
    if (version === searchVersion) searchError.value = e.message
  } finally {
    if (version === searchVersion) loading.value = false
  }
}
async function importCnki() {
  if (importing.value) return
  importError.value = ''
  if (!cnki.value.title.trim()) {
    importError.value = '请输入论文标题。'
    return
  }
  importing.value = true
  try {
    const record = cnki.value
    const result = await api.importCnki({
      ...record,
      authors: record.authors.split(/[,，;；、\n]+/).map(name => name.trim()).filter(Boolean),
      published_at: record.published_at || null, doi: record.doi.trim() || null, url: record.url.trim() || null
    })
    cnki.value = emptyRecord()
    showCnki.value = false
    ElMessage.success(result.message)
  } catch (e) {
    if (showCnki.value) importError.value = e.message
  } finally { importing.value = false }
}
async function toggleFavorite(paper) {
  if (!favoriteReady.value || favoriteBusyId.value !== null) return
  favoriteBusyId.value = paper.id
  try {
    const exists = favorites.value.some(x => x.id === paper.id)
    if (exists) {
      await api.removeFavorite(paper.id)
      favorites.value = favorites.value.filter(x => x.id !== paper.id)
      ElMessage.success('已取消收藏')
    } else {
      await api.addFavorite(paper.id)
      favorites.value.unshift({...paper, reading_status: 'unread', favorite_note: ''})
      ElMessage.success('已加入论文库')
    }
  } catch (e) { ElMessage.error(e.message) }
  finally { favoriteBusyId.value = null }
}
function updateFavorite(updated) {
  favorites.value = favorites.value.map(paper => paper.id === updated.paper_id ? {...paper, ...updated} : paper)
}
function isFavorite(paper) { return favorites.value.some(x => x.id === paper.id) }
function fmtDate(value) { return value ? String(value).slice(0, 10) : '日期未知' }
function openPaper(event, id) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  listTitleLink = event.currentTarget
  window.history.pushState({fromPaperList: true}, '', `#paper/${id}`)
  void syncPaperRoute()
}
function backToList() {
  if (window.history.state?.fromPaperList) {
    window.history.back()
  } else {
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
    void syncPaperRoute()
  }
}
function selectList(nextTab) {
  tab.value = nextTab
  if (paperId.value !== null) backToList()
}
async function syncPaperRoute() {
  const previous = paperId.value
  const next = paperIdFromHash()
  if (previous === next) return
  if (previous === null) listScroll = window.scrollY
  paperId.value = next
  if (next === null && !initializing.value && savedProfile.value && !discoveryStarted) void search(true)
  await nextTick()
  if (paperId.value !== next) return
  if (next !== null) {
    window.scrollTo(0, 0)
    detailHeading.value?.focus({preventScroll: true})
  } else {
    window.scrollTo(0, listScroll)
    listTitleLink?.focus({preventScroll: true})
  }
}
async function testAI() {
  try { const r = await api.testAI(); ElMessage.success(r.message || 'AI 连接成功') }
  catch (e) { ElMessage.error(e.message) }
}
onMounted(() => {
  window.addEventListener('hashchange', syncPaperRoute)
  void init()
})
onBeforeUnmount(() => window.removeEventListener('hashchange', syncPaperRoute))
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand"><div class="logo">P</div><div><b>PaperRadar</b><small>RESEARCH WORKSPACE</small></div></div>
      <p class="nav-title">工作空间</p>
      <button aria-label="论文发现" :class="{active:tab==='discover'}" class="nav" @click="selectList('discover')">⌕　论文发现</button>
      <button aria-label="我的论文库" :class="{active:tab==='library'}" class="nav" @click="selectList('library')">▤　我的论文库 <span>{{ favorites.length }}</span></button>
      <div class="side-bottom">
        <div class="status-card">
          <p><i :class="{ok:online}"></i> 后端服务 <b>{{ online ? '在线' : '离线' }}</b></p>
          <p><i :class="{ok:aiConfigured}"></i> DeepSeek API <b>{{ aiConfigured ? '已配置' : '未配置' }}</b></p>
          <el-button size="small" plain type="primary" class="test-btn" @click="testAI">测试 AI 连接</el-button>
        </div>
        <div class="profile-mini"><span>D</span><div><b>Demo User</b><small>个人研究空间</small></div></div>
      </div>
    </aside>

    <main class="main">
      <header class="topbar"><div><small>PaperRadar　/　工作空间</small><h1 ref="detailHeading" tabindex="-1">{{ paperId !== null ? '论文详情' : (tab==='discover' ? '论文发现' : '我的论文库') }}</h1></div><span class="top-tag">PERSONALIZED RESEARCH</span></header>
      <div v-if="paperId !== null" class="content">
        <PaperDetail :paper-id="paperId" :favorites="favorites" :extra-sources="extraSources"
          :favorite-ready="favoriteReady" :favorite-busy="String(favoriteBusyId)===paperId"
          :ai-configured="aiConfigured" @back="backToList" @favorite="toggleFavorite" @favorite-saved="updateFavorite"/>
      </div>
      <div v-show="paperId === null" class="content">
        <section v-if="tab==='discover'" class="hero">
          <div><small>AI-POWERED LITERATURE DISCOVERY</small><h2>让前沿研究，<em>触手可及。</em></h2><p>根据你的研究兴趣，发现论文、理解方法、整理知识。</p></div>
          <div class="hero-orbit"><span>NLP</span><b>PR</b><i>RAG</i></div>
        </section>

        <section v-if="tab==='discover'" class="panel">
          <div class="section-head"><div><small>YOUR RESEARCH PROFILE</small><h3>我的研究兴趣</h3><p>设置研究领域，帮助 PaperRadar 理解你关注的方向。</p></div><el-button type="primary" :loading="saving" :disabled="initializing" @click="saveProfile">保存设置</el-button></div>
          <label>研究领域</label>
          <el-select v-model="profile.fields" multiple filterable placeholder="选择研究领域" style="width:100%">
            <el-option v-for="f in fields" :key="f" :label="f" :value="f"/>
          </el-select>
          <label>自定义关键词</label>
          <div class="keywords"><el-tag v-for="k in profile.keywords" :key="k" closable @close="profile.keywords=profile.keywords.filter(x=>x!==k)">{{ k }}</el-tag><input v-model="keywordInput" placeholder="输入关键词后按 Enter" @keyup.enter="addKeyword"><button @click="addKeyword">＋ 添加</button></div>
          <label>论文时间范围</label>
          <el-radio-group v-model="profile.date_range" size="small">
            <el-radio-button value="7d">最近 7 天</el-radio-button><el-radio-button value="30d">最近 30 天</el-radio-button><el-radio-button value="90d">最近 90 天</el-radio-button><el-radio-button value="all">不限时间</el-radio-button>
          </el-radio-group>
        </section>

        <section v-if="tab==='discover'" class="search-area">
          <div class="section-head"><div><small>DISCOVER KNOWLEDGE</small><h3>智能论文检索</h3></div><el-button plain @click="importError=''; showCnki=true">导入知网题录</el-button></div>
          <div class="searchbar"><span>⌕</span><input v-model="query" maxlength="200" placeholder="输入研究主题、论文关键词或技术方向..." @keyup.enter="!initializing && search()"><el-select v-model="source" aria-label="论文来源" style="width:130px"><el-option label="全部来源" value="all"/><el-option label="arXiv" value="arxiv"/><el-option label="OpenAlex" value="openalex"/><el-option label="知网题录" value="cnki"/></el-select><el-button type="primary" :disabled="initializing" :loading="loading && mode==='manual'" @click="search()">搜索论文</el-button></div>
          <div class="interest-search"><el-button plain :disabled="initializing" :loading="loading && mode==='interest'" @click="search(true)">为你发现</el-button><span>使用已保存的兴趣和时间范围</span></div>
          <div class="quick">热门检索：<button @click="query='retrieval augmented generation';search()">RAG</button><button @click="query='large language model';search()">Large Language Models</button><button @click="query='AI agents';search()">AI Agents</button></div>
        </section>

        <Recommendations v-if="tab==='discover'" :key="recommendationVersion" @open="openPaper"/>
        <PaperComparison v-if="tab==='library'" :favorites="favorites" :configured="aiConfigured"/>

        <section class="results">
          <div class="section-head"><div><h3>{{ tab==='library' ? '我的收藏' : (mode==='interest' ? '为你发现' : '论文检索结果') }}</h3>
            <p v-if="tab==='discover' && searchInfo">{{ dateLabels[searchInfo.date_range] }} · 按相关性排序</p></div>
            <span class="count">{{ tab==='library' ? favorites.length : papers.length }} 篇论文</span></div>
          <label v-if="tab==='library'" class="library-filter">阅读状态
            <select v-model="libraryStatus">
              <option value="all">全部</option><option value="unread">未读</option><option value="reading">阅读中</option><option value="read">已读</option>
            </select>
          </label>
          <p v-if="tab==='discover' && searchInfo" class="search-terms">检索词：{{ searchInfo.terms.join(' · ') }}</p>
          <p v-if="tab==='discover' && (initializing || loading)" role="status">正在查找论文…</p>
          <div v-if="tab==='discover' && searchError" class="errors" role="alert">{{ searchError }}
            <el-button size="small" @click="mode==='interest' && !savedProfile ? init() : search(mode==='interest')">重试</el-button>
          </div>
          <div v-if="tab==='discover' && errors.length" class="errors" role="status"><b>数据源检索失败：</b><span v-for="e in errors" :key="e.source">{{sourceLabels[e.source]}}：{{e.message}}；</span><el-button size="small" @click="search(mode==='interest')">重新检索</el-button></div>
          <el-pagination v-if="tab==='discover' && papers.length > pageSize" v-model:current-page="page"
            :page-size="pageSize" :total="papers.length" layout="prev, pager, next" class="paper-pagination"/>
          <article v-for="paper in shownPapers" :key="paper.id" class="paper">
            <div class="meta"><span :class="['source',paper.source]">{{ sourceLabels[paper.source] }}</span><span v-for="other in (paper.sources || []).filter(name => name !== paper.source)" :key="other" :class="['source',other]">{{ sourceLabels[other] }}</span><span>{{ fmtDate(paper.published_at) }}</span><span v-if="paper.venue">{{ paper.venue }}</span></div>
            <h4><a :href="`#paper/${paper.id}`" @click="openPaper($event, paper.id)">{{ paper.title }}</a></h4>
            <p class="authors">{{ (paper.authors||[]).slice(0,5).join(' · ') || '作者信息暂缺' }}</p>
            <p class="abstract">{{ paper.abstract || '暂无摘要，请打开原始来源查看。' }}</p>
            <div v-if="tab==='discover' && paper.matches?.length" class="match-tags">
              <el-tag v-for="match in paper.matches" :key="match.term" size="small" effect="plain">{{ match.field === 'title' ? '标题' : '摘要' }}匹配 {{ match.term }}</el-tag>
            </div>
            <div class="paper-foot"><span>{{ paper.doi ? 'DOI：'+paper.doi : '来源：'+paper.source }}</span><button :disabled="!favoriteReady || favoriteBusyId!==null" @click="toggleFavorite(paper)">{{ isFavorite(paper) ? '★ 已收藏' : '☆ 收藏论文' }}</button></div>
            <details v-if="tab==='library'" class="library-notes">
              <summary>{{ ({unread:'未读',reading:'阅读中',read:'已读'})[paper.reading_status] || '未读' }} · 阅读笔记</summary>
              <FavoriteNotes :favorite="paper" @saved="updateFavorite"/>
            </details>
          </article>
          <div v-if="tab==='library' && !shownPapers.length" class="empty"><b>{{ favorites.length ? '当前筛选没有论文' : '论文库还是空的' }}</b><p v-if="!favorites.length">在论文发现页面收藏感兴趣的论文。</p><el-button v-if="favorites.length" @click="libraryStatus='all'">查看全部收藏</el-button><el-button v-else @click="tab='discover'">去发现论文</el-button></div>
          <div v-else-if="tab==='discover' && !shownPapers.length && !initializing && !loading && !searchError" class="empty">
            <b>{{ mode==='interest' && !hasInterests ? '保存研究兴趣，开始发现论文' : '本次检索没有匹配的论文' }}</b>
            <p>{{ mode==='manual' ? '可调整关键词、时间范围或论文来源后重试。' : '可在上方添加研究领域或关键词，调整日期后保存。' }}</p>
          </div>
        </section>
        <footer>PaperRadar <span>论文元数据以原始数据源为准，AI 生成内容需结合论文原文核验。</span></footer>
      </div>
    </main>
    <el-dialog v-model="showCnki" title="导入知网题录" width="min(580px, 92vw)" :close-on-click-modal="!importing">
      <el-form :model="cnki" label-position="top" @submit.prevent="importCnki">
        <el-form-item label="论文标题" required><el-input v-model="cnki.title" maxlength="1000"/></el-form-item>
        <el-form-item label="作者"><el-input v-model="cnki.authors" placeholder="多位作者用逗号分隔"/></el-form-item>
        <el-form-item label="摘要"><el-input v-model="cnki.abstract" type="textarea" :rows="3"/></el-form-item>
        <el-form-item label="发表日期"><el-date-picker v-model="cnki.published_at" type="date" value-format="YYYY-MM-DD" placeholder="选择日期"/></el-form-item>
        <el-form-item label="期刊或会议"><el-input v-model="cnki.venue"/></el-form-item>
        <el-form-item label="DOI"><el-input v-model="cnki.doi"/></el-form-item>
        <el-form-item label="原文链接"><el-input v-model="cnki.url"/></el-form-item>
        <el-alert v-if="importError" :title="importError" type="error" :closable="false" show-icon/>
      </el-form>
      <template #footer>
        <el-button :disabled="importing" @click="showCnki=false">取消</el-button>
        <el-button type="primary" :loading="importing" @click="importCnki">导入题录</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.interest-search { display: flex; align-items: center; gap: 12px; margin-top: 12px; }
.interest-search span, .search-terms { color: #52627b; font-size: 13px; }
.paper-pagination { margin: 12px 0; flex-wrap: wrap; }
.match-tags { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
.library-filter { display: inline-flex; align-items: center; gap: 8px; margin-top: 12px; }
.library-filter select { border: 1px solid #c9d4e4; border-radius: 5px; padding: 5px; }
.library-notes { font-size: 13px; padding-top: 8px; color: #465674; }
.library-notes summary { cursor: pointer; }
</style>
