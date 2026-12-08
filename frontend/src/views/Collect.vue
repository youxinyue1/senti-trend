<template>
  <div>
    <section class="card">
      <div class="section-head">
        <div>
          <h3>手动执行</h3>
          <p>采集成功后自动进入清洗、去重、聚类、情感与热度计算；重新分析只重算结果，不重新采数</p>
        </div>
      </div>
      <div class="run-bar">
        <label class="field">数据源
          <select v-model="sourceId">
            <option v-for="item in sourceList" :key="item.id" :value="item.id">{{ item.name }}</option>
          </select>
        </label>
        <label class="field">关键词（留空则按游标全量拉取）
          <input v-model="keyword" placeholder="可选">
        </label>
        <div class="run-actions">
          <button class="btn primary" :disabled="running || !sourceId" @click="runCollect">
            {{ running ? '执行中…' : '立即采集' }}
          </button>
          <button class="btn" :disabled="running" @click="runRefresh">重新分析</button>
          <button class="btn" :disabled="running" @click="load">刷 新</button>
        </div>
      </div>
      <div class="pulse-wrap" :class="{ live: running }">
        <div class="pulse" aria-hidden="true">
          <svg viewBox="0 0 260 34" preserveAspectRatio="none">
            <path class="trace-base" d="M0 17 H44 L50 17 L54 6 L58 29 L63 13 L68 17 H108 L114 17 L118 5 L122 31 L127 12 L132 17 H176 L182 17 L186 8 L190 28 L195 14 L200 17 H260" />
          </svg>
          <svg viewBox="0 0 260 34" preserveAspectRatio="none" class="glow">
            <path class="trace-glow" d="M0 17 H44 L50 17 L54 6 L58 29 L63 13 L68 17 H108 L114 17 L118 5 L122 31 L127 12 L132 17 H176 L182 17 L186 8 L190 28 L195 14 L200 17 H260" />
          </svg>
        </div>
        <span class="pulse-note">{{ running ? '正在跑采集任务…' : '波形平稳 · 等待下一次触发' }}</span>
        <span class="pulse-hz">{{ running ? 'RUNNING' : 'IDLE' }}</span>
      </div>
      <p v-if="message" class="run-message" :class="{ bad: messageBad }">{{ message }}</p>
    </section>

    <section class="card">
      <div class="section-head">
        <div><h3>数据源</h3><p>FILE 读本地 CSV，MOCK 为内置生成器，API 走第三方接口</p></div>
        <span class="stamp">{{ sourceList.length }} 个已配置</span>
      </div>
      <div v-if="sourceList.length" class="table-wrap">
        <table>
          <thead>
            <tr><th>名称</th><th>类型</th><th>端点</th><th class="num">限速 / 分钟</th><th class="num">累计任务</th><th>最近执行</th></tr>
          </thead>
          <tbody>
            <tr v-for="item in sourceList" :key="item.id">
              <td>{{ item.name }}</td>
              <td>{{ item.type }}</td>
              <td class="muted">{{ item.endpoint || '—' }}</td>
              <td class="num tnum">{{ item.rate_limit }}</td>
              <td class="num tnum">{{ item.task_count }}</td>
              <td class="tnum">{{ time(item.last_run) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">暂无数据源</p>
    </section>

    <section class="card">
      <div class="section-head">
        <div><h3>采集任务</h3><p>最近 20 次；失败任务最多重试 3 次并记录原因</p></div>
      </div>

      <!-- 任务节律：每次采集留一个格子，颜色就是结果 -->
      <div v-if="tasks.length" class="matrix">
        <span class="mt-label">节 律</span>
        <div class="mt-cells">
          <span v-for="task in tasks" :key="task.task_id" class="cell"
                :class="String(task.status).toLowerCase()"
                :title="`#${String(task.task_id).slice(0, 8)} ${statusText(task.status)} · ${time(task.plan_time)}`"></span>
        </div>
        <div class="mt-key">
          <i class="cell success"></i>成功
          <i class="cell failed"></i>失败
          <i class="cell running"></i>运行中
        </div>
        <span class="mt-rate tnum">{{ successCount }} / {{ tasks.length }}</span>
      </div>

      <p v-if="error" class="error">{{ error }}</p>
      <div v-else-if="tasks.length" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>任务号</th><th>数据源</th><th>关键词</th><th>状态</th>
              <th class="num">新增</th><th class="num">重试</th><th>开始时间</th><th>失败原因</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="task in recentTasks" :key="task.task_id">
              <td class="tnum">#{{ String(task.task_id).slice(0, 8) }}</td>
              <td>{{ sourceName(task.source_id) }}</td>
              <td>{{ task.keyword || '—' }}</td>
              <td><span class="state" :class="String(task.status).toLowerCase()">{{ statusText(task.status) }}</span></td>
              <td class="num tnum">{{ task.fetch_count }}</td>
              <td class="num tnum">{{ task.retry_count }}</td>
              <td class="tnum">{{ time(task.plan_time) }}</td>
              <td class="reason">{{ task.error_msg || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">还没有执行过采集任务</p>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { collectTasks, refreshAnalysis, sources, triggerCollect } from '../api'

const sourceList = ref([])
const tasks = ref([])
/* 节律矩阵用全部任务，表格只列最近几条，避免页面被表行拖长 */
const recentTasks = computed(() => tasks.value.slice(0, 6))
const successCount = computed(() => tasks.value.filter(task => task.status === 'SUCCESS').length)
const sourceId = ref(null)
const keyword = ref('')
const running = ref(false)
const message = ref('')
const messageBad = ref(false)
const error = ref('')

const time = value => value ? String(value).replace('T', ' ').slice(5, 19) : '—'
const statusText = value => ({ SUCCESS: '成功', FAILED: '失败', RUNNING: '运行中', PENDING: '待执行' }[value] || value)
const sourceName = id => sourceList.value.find(item => item.id === id)?.name || `#${id}`

function notify(text, bad = false) {
  message.value = text
  messageBad.value = bad
}

async function load() {
  error.value = ''
  try {
    const [sourceData, taskData] = await Promise.all([sources(), collectTasks()])
    sourceList.value = sourceData
    tasks.value = taskData
    if (!sourceId.value && sourceData.length) sourceId.value = sourceData[0].id
  } catch (e) {
    error.value = e.message
  }
}

async function runCollect() {
  running.value = true
  notify('')
  try {
    const task = await triggerCollect(sourceId.value, keyword.value)
    if (task.status === 'SUCCESS') {
      notify(`采集成功：本轮新增 ${task.fetch_count} 条，重试 ${task.retry_count} 次。话题与热度已同步刷新。`)
    } else {
      notify(`采集失败：${task.error_msg || '未知原因'}`, true)
    }
    await load()
  } catch (e) {
    notify(e.message, true)
  } finally {
    running.value = false
  }
}

async function runRefresh() {
  running.value = true
  notify('')
  try {
    await refreshAnalysis()
    notify('已重新计算情感占比与话题热度，可回到榜单查看最新结果。')
    await load()
  } catch (e) {
    notify(e.message, true)
  } finally {
    running.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.run-bar { display: grid; grid-template-columns: 1.2fr 1.6fr auto; gap: 30px; align-items: end; padding-top: 22px; }
.run-actions { display: flex; gap: 18px; padding-bottom: 2px; }

/* 心电波形：一层淡底 + 一层朱红扫描，空闲时慢慢扫，跑任务时扫得快 */
.pulse-wrap { display: flex; align-items: center; gap: 16px; margin-top: 26px; }
.pulse { position: relative; flex: none; width: 260px; height: 34px; }
.pulse svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.trace-base { fill: none; stroke: var(--ink-3); stroke-width: 1.1; opacity: .45; }
.trace-glow { fill: none; stroke: var(--neg); stroke-width: 1.4; }
.glow {
  -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 22%, #000 38%, transparent 55%);
  mask-image: linear-gradient(90deg, transparent 0, #000 22%, #000 38%, transparent 55%);
  -webkit-mask-size: 62% 100%; mask-size: 62% 100%;
  -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  animation: sweep 5.5s linear infinite;
}
@keyframes sweep {
  from { -webkit-mask-position: -60% 0; mask-position: -60% 0; }
  to { -webkit-mask-position: 160% 0; mask-position: 160% 0; }
}
.pulse-note { font-size: 11.5px; letter-spacing: .08em; color: var(--ink-3); }
.pulse-hz {
  margin-left: auto; font-family: var(--num); font-size: 10.5px;
  letter-spacing: .18em; color: var(--ink-3);
}
.pulse-wrap.live .glow { animation-duration: 1.6s; }
.pulse-wrap.live .pulse-note { color: var(--neg); }
.pulse-wrap.live .pulse-hz { color: var(--neg); }

/* 任务节律：每次采集一个小方格 */
.matrix { display: flex; align-items: center; gap: 20px; padding: 20px 0 22px; border-bottom: 1px solid var(--line-soft); }
.mt-label { font-size: 10.5px; letter-spacing: .24em; color: var(--ink-3); }
.mt-cells { display: flex; flex-wrap: wrap; gap: 8px; }
.cell { display: inline-block; width: 13px; height: 13px; }
.cell.success { background: var(--pos); }
.cell.failed { background: var(--neg); }
.cell.running { background: var(--warn); }
.cell.pending { background: var(--line); }
.mt-key {
  display: flex; align-items: center; gap: 7px; margin-left: auto;
  font-size: 10.5px; letter-spacing: .08em; color: var(--ink-3);
}
.mt-key i { width: 9px; height: 9px; }
.mt-rate {
  font-family: var(--num); font-size: 11px; letter-spacing: .12em;
  color: var(--ink-3); padding-left: 18px; border-left: 1px solid var(--line);
}

.run-message { margin: 18px 0 0; padding-top: 12px; border-top: 1px solid var(--line); color: var(--pos); font-size: 13px; line-height: 1.85; }
.run-message.bad { color: var(--neg); }
.num { text-align: right; }
.state.success { color: var(--pos); }
.state.failed { color: var(--neg); }
.state.running, .state.pending { color: var(--warn); }
.reason { max-width: 250px; font-size: 11.5px; color: var(--ink-3); line-height: 1.65; }
@media (max-width: 1080px) { .run-bar { grid-template-columns: 1fr; } }
</style>
