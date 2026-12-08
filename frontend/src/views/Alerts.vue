<template>
  <div>
    <section class="card">
      <div class="section-head">
        <div><h2>巡检漏斗</h2><p>{{ lastRunData.runAt ? `最近巡检：${time(lastRunData.runAt)}` : '尚未执行巡检' }}</p></div>
        <button class="btn primary" :disabled="evaluating" @click="runEvaluation">
          {{ evaluating ? '巡检中…' : '立即巡检' }}
        </button>
      </div>
      <div class="funnel-grid">
        <div><strong>{{ lastRunData.checkedRuleCount || 0 }}</strong><span>检查规则</span></div>
        <div class="triggered"><strong>{{ lastRunData.triggeredCount || 0 }}</strong><span>新触发</span></div>
        <div class="suppressed"><strong>{{ lastRunData.suppressedCount || 0 }}</strong><span>未读抑制</span></div>
        <div><strong>{{ skippedCount }}</strong><span>条件未满足</span></div>
      </div>
      <div v-if="runRules.length" class="table-wrap run-table">
        <table>
          <thead><tr><th>规则</th><th>绑定话题</th><th>当前热度</th><th>负面占比</th><th>结果</th><th>跳过 / 抑制原因</th></tr></thead>
          <tbody>
            <tr v-for="rule in runRules" :key="rule.ruleId">
              <td>#{{ rule.ruleId }}</td><td>{{ rule.topicName }}</td>
              <td>{{ rule.heatValue.toFixed(1) }}</td><td>{{ ratio(rule.negRatio) }}</td>
              <td>{{ resultText(rule.status) }}</td><td>{{ rule.skipReason || '-' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <div class="section-head">
        <div><h2>预警中心</h2><p>按触发时间倒序展示预警快照</p></div>
        <div class="toolbar">
          <select v-model="status" aria-label="按状态筛选" @change="load">
            <option value="">全部状态</option><option value="UNREAD">未读</option>
            <option value="READ">已读</option><option value="HANDLED">已处理</option>
          </select>
          <button class="btn" :disabled="loading" @click="load">刷新</button>
          <button class="btn" :disabled="loading" @click="markAll">全部已读</button>
        </div>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p v-else-if="loading" class="empty">加载中…</p>
      <div v-else-if="items.length" class="table-wrap">
        <table>
          <thead><tr><th>编号</th><th>话题</th><th>触发时间</th><th>热度</th><th>负面占比</th><th>渠道</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="alert in items" :key="alert.recordId">
              <td>#{{ alert.recordId }}</td>
              <td><RouterLink class="topic-link" :to="`/topics/${alert.topicId}`">{{ alert.topicName }}</RouterLink></td>
              <td>{{ time(alert.triggerTime) }}</td><td>{{ alert.heatValue.toFixed(1) }}</td>
              <td class="negative">{{ ratio(alert.negRatio) }}</td><td>{{ alert.channel }}</td>
              <td><span class="status-tag" :class="alert.status.toLowerCase()">{{ statusText(alert.status) }}</span></td>
              <td><button v-if="alert.status === 'UNREAD'" class="btn small" @click="markOne(alert.recordId)">标记已读</button><span v-else class="muted">-</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">当前筛选条件下暂无预警</p>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { alerts, evaluate, lastRun, readAlert, readAll } from '../api'

const items = ref([])
const lastRunData = ref({ rules: [] })
const status = ref('')
const loading = ref(false)
const evaluating = ref(false)
const error = ref('')

const runRules = computed(() => lastRunData.value.rules || [])
const skippedCount = computed(() => Math.max(0,
  (lastRunData.value.checkedRuleCount || 0) - (lastRunData.value.triggeredCount || 0) - (lastRunData.value.suppressedCount || 0)))

const time = value => value ? value.replace('T', ' ').slice(0, 16) : '-'
const ratio = value => value == null ? '-' : `${(value * 100).toFixed(0)}%`
const statusText = value => ({ UNREAD: '未读', READ: '已读', HANDLED: '已处理' }[value] || value)
const resultText = value => ({ TRIGGERED: '新触发', SUPPRESSED: '已抑制', SKIPPED: '已跳过' }[value] || value)
const notifyChanged = () => window.dispatchEvent(new Event('alerts-changed'))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [alertData, runData] = await Promise.all([alerts(status.value), lastRun()])
    items.value = alertData
    lastRunData.value = runData
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function runEvaluation() {
  evaluating.value = true
  error.value = ''
  try {
    await evaluate()
    notifyChanged()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    evaluating.value = false
  }
}

async function markOne(id) {
  error.value = ''
  try {
    await readAlert(id)
    notifyChanged()
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function markAll() {
  error.value = ''
  try {
    await readAll()
    notifyChanged()
    await load()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<style scoped>
.funnel-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.funnel-grid div { display: flex; flex-direction: column; align-items: center; gap: 5px; padding: 16px; border-radius: 9px; background: #f8fafc; }
.funnel-grid strong { color: #475569; font-size: 25px; }
.funnel-grid span { color: #94a3b8; font-size: 12px; }
.funnel-grid .triggered { background: #fef2f2; }
.funnel-grid .triggered strong { color: #dc2626; }
.funnel-grid .suppressed { background: #fffbeb; }
.funnel-grid .suppressed strong { color: #d97706; }
.run-table { margin-top: 16px; }
.topic-link { color: #4f46e5; text-decoration: none; }
.negative { color: #dc2626; }
@media (max-width: 700px) { .funnel-grid { grid-template-columns: repeat(2, 1fr); } }
</style>
