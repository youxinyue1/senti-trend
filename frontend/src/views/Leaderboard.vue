<template>
  <div>
    <section class="summary-grid">
      <div v-for="item in summaryItems" :key="item.label" class="card metric">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
      </div>
    </section>

    <section class="card">
      <div class="section-head">
        <div>
          <h2>热点话题榜单</h2>
          <p>按当前热度降序，点击话题查看详情</p>
        </div>
        <button class="btn" :disabled="loading" @click="load">刷新</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-else-if="loading" class="empty">加载中…</p>
      <div v-else-if="items.length" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>排名</th><th>话题</th><th class="heat-column">热度</th>
              <th>正向占比</th><th>负向占比</th><th>帖子数</th><th>最近活跃</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(topic, index) in items" :key="topic.topicId" class="clickable"
                tabindex="0" @click="openDetail(topic)" @keydown.enter="openDetail(topic)">
              <td><span class="rank">{{ index + 1 }}</span></td>
              <td class="topic-name">{{ topic.name }}</td>
              <td>
                <div class="heat-line"><strong>{{ Number(topic.heat).toFixed(1) }}</strong><span>/ 100</span></div>
                <div class="heat-track"><i :style="{ width: `${Math.min(100, Math.max(0, topic.heat))}%` }"></i></div>
              </td>
              <td class="positive">{{ ratio(topic.posRatio) }}</td>
              <td class="negative">{{ ratio(topic.negRatio) }}</td>
              <td>{{ topic.postCount }}</td>
              <td>{{ time(topic.lastSeen) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">暂无榜单数据</p>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ranking, summary } from '../api'

const router = useRouter()
const items = ref([])
const overview = ref({})
const loading = ref(false)
const error = ref('')

const summaryItems = computed(() => [
  { label: '活跃话题', value: overview.value.activeTopicCount ?? '-' },
  { label: '24 小时帖子', value: overview.value.posts24h ?? '-' },
  { label: '未读预警', value: overview.value.unreadAlertCount ?? '-' },
  { label: '启用规则', value: overview.value.enabledRuleCount ?? '-' }
])

const ratio = value => value == null ? '-' : `${(value * 100).toFixed(0)}%`
const time = value => value ? value.replace('T', ' ').slice(0, 16) : '-'
const openDetail = topic => router.push(`/topics/${topic.topicId}`)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [rankingData, summaryData] = await Promise.all([ranking(), summary()])
    items.value = rankingData
    overview.value = summaryData
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.heat-column { min-width: 180px; }
.rank { display: inline-grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; background: #eef2ff; color: #4f46e5; font-weight: 700; }
.topic-name { font-weight: 600; }
.heat-line { display: flex; align-items: baseline; gap: 4px; }
.heat-line span { color: #94a3b8; font-size: 12px; }
.heat-track { height: 6px; margin-top: 6px; overflow: hidden; border-radius: 6px; background: #f1f5f9; }
.heat-track i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #fb923c, #ef4444); }
.positive { color: #15803d; }
.negative { color: #dc2626; }
</style>
