<template>
  <div>
    <section class="card">
      <div class="section-head">
        <div>
          <h3>检索条件</h3>
          <p>关键词匹配正文，可与话题、平台、极性任意组合</p>
        </div>
        <span class="stamp">共 {{ total }} 条结果</span>
      </div>
      <div class="filters">
        <label class="field">关键词
          <input v-model="filters.keyword" placeholder="如：涨价、海边、考试" @keyup.enter="apply">
        </label>
        <label class="field">话题
          <select v-model="filters.topicId">
            <option value="">全部话题</option>
            <option v-for="topic in topics" :key="topic.topicId" :value="topic.topicId">{{ topic.name }}</option>
          </select>
        </label>
        <label class="field">平台
          <select v-model="filters.platform">
            <option value="">全部平台</option>
            <option v-for="item in platforms" :key="item" :value="item">{{ platformText(item) }}</option>
          </select>
        </label>
        <label class="field">极性
          <select v-model="filters.label">
            <option value="">全部</option>
            <option value="POS">正向</option>
            <option value="NEU">中性</option>
            <option value="NEG">负向</option>
          </select>
        </label>
        <div class="filter-actions">
          <button class="btn primary" :disabled="loading" @click="apply">检 索</button>
          <button class="btn" :disabled="loading" @click="reset">清 空</button>
        </div>
      </div>
    </section>

    <!-- 概览带：一页结果的极性构成与平台出处，先看轮廓再看条目 -->
    <section v-if="items.length" class="overview">
      <div class="ov-polar">
        <div class="ov-bar">
          <span class="seg pos" :style="{ width: `${labelShare.pos}%` }"></span>
          <span class="seg neu" :style="{ width: `${labelShare.neu}%` }"></span>
          <span class="seg neg" :style="{ width: `${labelShare.neg}%` }"></span>
        </div>
        <p class="ov-legend">
          <span class="k pos">正向 <b class="tnum">{{ labelCount.pos }}</b></span>
          <span class="k neu">中性 <b class="tnum">{{ labelCount.neu }}</b></span>
          <span class="k neg">负向 <b class="tnum">{{ labelCount.neg }}</b></span>
          <span class="k muted">共 {{ items.length }} 条</span>
        </p>
      </div>
      <div class="ov-plat">
        <p v-for="row in platformStats" :key="row.name" class="plat-row">
          <em>{{ row.name }}</em>
          <span class="mini"><i :style="{ width: `${row.share}%` }"></i></span>
          <b class="tnum">{{ row.count }}</b>
        </p>
      </div>
    </section>

    <section class="card">
      <div class="section-head">
        <div>
          <h3>帖子明细</h3>
          <p>按发布时间倒序，判定列同时给出通道与置信度</p>
        </div>
        <div class="pager">
          <button class="btn small" :disabled="page <= 1 || loading" @click="turn(-1)">上一页</button>
          <span class="tnum">{{ page }} / {{ pages || 1 }}</span>
          <button class="btn small" :disabled="page >= pages || loading" @click="turn(1)">下一页</button>
        </div>
      </div>

      <p v-if="error" class="error">{{ error }}</p>
      <p v-else-if="loading" class="empty">检索中…</p>
      <div v-else-if="items.length" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th class="col-content">正文</th>
              <th>话题</th><th>平台</th><th>发布时间</th>
              <th class="col-num">赞</th><th>极性</th><th>判定</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(post, index) in items" :key="post.postId" class="row-in"
                :style="{ animationDelay: `${index * .028}s` }">
              <td class="content">{{ post.content }}</td>
              <td>
                <RouterLink v-if="post.topicId" class="topic-link" :to="`/topics/${post.topicId}`">
                  {{ post.topicName }}
                </RouterLink>
                <span v-else class="muted">未归属</span>
              </td>
              <td>{{ platformText(post.platform) }}</td>
              <td class="nowrap tnum">{{ time(post.publishTime) }}</td>
              <td class="col-num tnum">{{ post.likeCount }}</td>
              <td><span class="label" :class="(post.label || '').toLowerCase()">{{ labelText(post.label) }}</span></td>
              <td class="method">
                {{ post.method || '—' }}
                <em v-if="post.confidence === 'LOW'">低置信</em>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">没有符合条件的帖子，试试放宽筛选</p>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ranking, searchPosts } from '../api'

const topics = ref([])
const items = ref([])
const total = ref(0)
const pages = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')
const platforms = ['weibo', 'zhihu', 'tieba', 'xiaohongshu']
const filters = reactive({ keyword: '', topicId: '', platform: '', label: '' })

const time = value => value ? value.replace('T', ' ').slice(5, 16) : '—'
const PLATFORM_TEXT = { weibo: '微博', xiaohongshu: '小红书', zhihu: '知乎', tieba: '贴吧', douyin: '抖音', bilibili: 'B 站' }
const platformText = value => PLATFORM_TEXT[value] || value || '其他'
const labelText = value => ({ POS: '正向', NEU: '中性', NEG: '负向' }[value] || '未判定')

/* 极性构成：当前这一页结果的分布，用作概览带 */
const labelCount = computed(() => {
  const base = { pos: 0, neu: 0, neg: 0 }
  items.value.forEach(post => {
    const key = String(post.label || '').toLowerCase()
    if (key === 'pos') base.pos += 1
    else if (key === 'neg') base.neg += 1
    else base.neu += 1
  })
  return base
})
const labelShare = computed(() => {
  const total = items.value.length || 1
  return {
    pos: (labelCount.value.pos / total) * 100,
    neu: (labelCount.value.neu / total) * 100,
    neg: (labelCount.value.neg / total) * 100
  }
})
const platformStats = computed(() => {
  const map = new Map()
  items.value.forEach(post => {
    const key = post.platform || '其他'
    const name = platformText(key)
    map.set(name, (map.get(name) || 0) + 1)
  })
  const max = Math.max(1, ...[...map.values()])
  return [...map.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([name, count]) => ({ name, count, share: (count / max) * 100 }))
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await searchPosts({ ...filters, page: page.value, size: 15 })
    items.value = data.items
    total.value = data.total
    pages.value = data.pages
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function apply() {
  page.value = 1
  load()
}

function reset() {
  Object.assign(filters, { keyword: '', topicId: '', platform: '', label: '' })
  apply()
}

function turn(step) {
  page.value += step
  load()
}

onMounted(async () => {
  load()
  try {
    topics.value = await ranking()
  } catch {
    // 话题下拉失败不影响关键词检索
  }
})
</script>

<style scoped>
/* 概览带：左边极性三段条，右边平台出处，中间一道竖线 */
.overview {
  display: grid; grid-template-columns: 1.4fr 1fr; gap: 0;
  padding: 4px 0 0;
}
.ov-polar { padding-right: 44px; }
.ov-bar { display: flex; height: 8px; margin-top: 4px; background: var(--line-soft); }
.ov-bar .seg { display: block; height: 8px; }
.ov-bar .pos { background: var(--pos); }
.ov-bar .neu { background: var(--neu); }
.ov-bar .neg { background: var(--neg); }
.ov-legend { display: flex; flex-wrap: wrap; gap: 8px 22px; margin: 16px 0 0; }
.ov-legend .k { font-size: 12px; letter-spacing: .06em; color: var(--ink-3); }
.ov-legend .k b { margin-left: 6px; font-family: var(--num); font-weight: 400; font-size: 15px; color: var(--ink); }
.ov-legend .k.pos b { color: var(--pos); }
.ov-legend .k.neg b { color: var(--neg); }
.ov-plat { padding-left: 44px; border-left: 1px solid var(--line); }
.plat-row { display: grid; grid-template-columns: 76px 1fr 34px; align-items: center; gap: 12px; margin: 0; }
.plat-row + .plat-row { margin-top: 9px; }
.plat-row em { font-style: normal; font-size: 11.5px; letter-spacing: .04em; color: var(--ink-3); }
.plat-row .mini { height: 3px; background: var(--line-soft); }
.plat-row .mini i { display: block; height: 3px; background: var(--ink-2); }
.plat-row b { font-family: var(--num); font-weight: 400; font-size: 12.5px; color: var(--ink); text-align: right; }

.filters {
  display: grid;
  grid-template-columns: 1.6fr 1.4fr 1fr .8fr auto;
  gap: 26px;
  padding-top: 22px;
  align-items: end;
}
.filter-actions { display: flex; gap: 16px; padding-bottom: 4px; }
.col-content { min-width: 320px; }
.content { max-width: 470px; line-height: 1.75; font-size: 13.5px; }
.nowrap { white-space: nowrap; }
.col-num { text-align: right; }
.topic-link { color: var(--ink); text-decoration: none; border-bottom: 1px solid var(--line); }
.topic-link:hover { border-bottom-color: var(--ink); }
.label.pos { color: var(--pos); }
.label.neg { color: var(--neg); }
.label.neu { color: var(--ink-3); }
.method { white-space: nowrap; font-size: 11.5px; letter-spacing: .06em; }
.method em { font-style: normal; color: var(--warn); margin-left: 6px; }
.pager { display: flex; align-items: center; gap: 12px; font-size: 11.5px; color: var(--ink-3); }
.pager .btn.small { margin-right: 0; }

/* 每翻一页，结果一条条落下来，像刚排好的版 */
.row-in { animation: none; }
@keyframes row-in {
  from { opacity: 0; transform: translateY(7px); }
}
@media (max-width: 1080px) {
  .filters { grid-template-columns: repeat(2, 1fr); }
  .filter-actions { grid-column: 1 / -1; }
}
@media (max-width: 620px) {
  .filters { grid-template-columns: 1fr; }
}
</style>
