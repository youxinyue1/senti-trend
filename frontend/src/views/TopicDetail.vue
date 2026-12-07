<template>
  <div>
    <RouterLink class="back-link" to="/">← 返回热点榜单</RouterLink>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="empty">加载中…</p>

    <template v-else-if="detail">
      <section class="card topic-header">
        <div>
          <span class="eyebrow">话题 #{{ detail.topic.topicId }}</span>
          <h2>{{ detail.topic.name }}</h2>
          <p>首次出现 {{ time(detail.topic.firstSeen) }} · 最近活跃 {{ time(detail.topic.lastSeen) }}</p>
        </div>
        <div class="topic-metrics">
          <div><strong>{{ Number(detail.topic.heat).toFixed(1) }}</strong><span>当前热度</span></div>
          <div><strong>{{ detail.topic.postCount }}</strong><span>累计帖子</span></div>
          <div><strong>{{ detail.alerts.length }}</strong><span>关联预警</span></div>
        </div>
      </section>

      <div class="chart-grid">
        <section class="card">
          <div class="section-head"><div><h3>近 24 小时帖子趋势</h3><p>按小时统计真实发帖量</p></div></div>
          <div ref="trendChartEl" class="chart"></div>
        </section>
        <section class="card">
          <div class="section-head"><div><h3>情感占比</h3><p>话题聚合正 / 负 / 中性占比</p></div></div>
          <div ref="sentimentChartEl" class="chart"></div>
        </section>
      </div>

      <section class="card">
        <div class="section-head"><div><h3>关键词</h3><p>字号随关键词权重变化</p></div></div>
        <div v-if="detail.keywords.length" class="keyword-cloud">
          <span v-for="keyword in detail.keywords" :key="keyword.word"
                :style="{ fontSize: `${13 + keyword.weight * 14}px`, opacity: 0.55 + keyword.weight * 0.45 }">
            {{ keyword.word }} <small>{{ keyword.weight.toFixed(2) }}</small>
          </span>
        </div>
        <p v-else class="empty">暂无关键词</p>
      </section>

      <section class="card">
        <div class="section-head"><div><h3>最新帖子与情感判定</h3><p>按发布时间倒序，最多 20 条</p></div></div>
        <div v-if="detail.posts.length" class="table-wrap">
          <table>
            <thead><tr><th>帖子内容</th><th>平台</th><th>发布时间</th><th>极性</th><th>得分</th><th>方法</th><th>判定理由</th></tr></thead>
            <tbody>
              <tr v-for="post in detail.posts" :key="post.postId">
                <td class="post-content">{{ post.content }}</td>
                <td>{{ post.platform }}</td>
                <td class="nowrap">{{ time(post.publishTime) }}</td>
                <td><span class="sentiment" :class="post.label?.toLowerCase()">{{ label(post.label) }}</span></td>
                <td>{{ post.score == null ? '-' : post.score.toFixed(2) }}</td>
                <td>{{ post.method || '-' }}</td>
                <td>{{ post.reason || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">暂无帖子</p>
      </section>

      <section class="card">
        <div class="section-head"><div><h3>该话题预警</h3><p>展示规则触发时的热度与负面占比快照</p></div></div>
        <div v-if="detail.alerts.length" class="table-wrap">
          <table>
            <thead><tr><th>记录</th><th>规则</th><th>触发时间</th><th>热度</th><th>负面占比</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="alert in detail.alerts" :key="alert.recordId">
                <td>#{{ alert.recordId }}</td><td>#{{ alert.ruleId }}</td>
                <td>{{ time(alert.triggerTime) }}</td><td>{{ alert.heatValue.toFixed(1) }}</td>
                <td>{{ ratio(alert.negRatio) }}</td>
                <td><span class="status-tag" :class="alert.status.toLowerCase()">{{ alert.status }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">该话题暂无预警</p>
      </section>
    </template>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import { topicDetail } from '../api'

const route = useRoute()
const detail = ref(null)
const loading = ref(false)
const error = ref('')
const trendChartEl = ref(null)
const sentimentChartEl = ref(null)
let trendChart
let sentimentChart

const time = value => value ? value.replace('T', ' ').slice(0, 16) : '-'
const ratio = value => value == null ? '-' : `${(value * 100).toFixed(0)}%`
const label = value => ({ POS: '正向', NEU: '中性', NEG: '负向' }[value] || '未判定')

async function load() {
  loading.value = true
  error.value = ''
  detail.value = null
  try {
    detail.value = await topicDetail(route.params.id)
    await nextTick()
    renderCharts()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  if (!detail.value || !trendChartEl.value || !sentimentChartEl.value) return
  trendChart?.dispose()
  sentimentChart?.dispose()
  trendChart = echarts.init(trendChartEl.value)
  trendChart.setOption({
    grid: { top: 20, right: 20, bottom: 30, left: 42 },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: detail.value.trend.map(item => item.hour.slice(11, 16)), axisLabel: { color: '#94a3b8' } },
    yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#edf2f7' } } },
    series: [{ name: '帖子数', type: 'line', smooth: true, data: detail.value.trend.map(item => item.postCount),
      lineStyle: { color: '#6366f1', width: 3 }, itemStyle: { color: '#6366f1' }, areaStyle: { color: '#e0e7ff' } }]
  })

  const sentiment = detail.value.sentiment
  sentimentChart = echarts.init(sentimentChartEl.value)
  sentimentChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}：{c}%' },
    legend: { bottom: 0 },
    color: ['#22c55e', '#94a3b8', '#ef4444'],
    series: [{ type: 'pie', radius: ['42%', '68%'], center: ['50%', '45%'],
      label: { formatter: '{b}\n{c}%' },
      data: [
        { name: '正向', value: Number(((sentiment.posRatio || 0) * 100).toFixed(2)) },
        { name: '中性', value: Number(((sentiment.neuRatio || 0) * 100).toFixed(2)) },
        { name: '负向', value: Number(((sentiment.negRatio || 0) * 100).toFixed(2)) }
      ] }]
  })
}

function resizeCharts() {
  trendChart?.resize()
  sentimentChart?.resize()
}

window.addEventListener('resize', resizeCharts)
onMounted(load)
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  trendChart?.dispose()
  sentimentChart?.dispose()
})
</script>

<style scoped>
.back-link { display: inline-block; margin-bottom: 14px; color: #4f46e5; text-decoration: none; font-size: 13px; }
.topic-header { display: flex; align-items: center; justify-content: space-between; gap: 24px; }
.topic-header h2 { margin: 6px 0; font-size: 23px; }
.topic-header p { margin: 0; color: #94a3b8; font-size: 12px; }
.eyebrow { color: #6366f1; font-size: 12px; }
.topic-metrics { display: flex; gap: 28px; }
.topic-metrics div { display: flex; flex-direction: column; align-items: center; gap: 5px; }
.topic-metrics strong { color: #312e81; font-size: 25px; }
.topic-metrics span { color: #94a3b8; font-size: 12px; }
.chart-grid { display: grid; grid-template-columns: 3fr 2fr; gap: 18px; }
.chart { height: 280px; }
.keyword-cloud { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 20px 30px; min-height: 100px; color: #4f46e5; }
.keyword-cloud small { color: #94a3b8; font-size: 10px; }
.post-content { min-width: 280px; max-width: 420px; }
.nowrap { white-space: nowrap; }
.sentiment { font-weight: 600; }
.sentiment.pos { color: #16a34a; }
.sentiment.neu { color: #64748b; }
.sentiment.neg { color: #dc2626; }
@media (max-width: 850px) {
  .topic-header { align-items: flex-start; flex-direction: column; }
  .topic-metrics { width: 100%; justify-content: space-between; }
  .chart-grid { grid-template-columns: 1fr; }
}
</style>
