<template>
  <div>
    <!-- 头版快讯：一条会自己走的横条 -->
    <section v-if="loop.length" class="ticker" aria-label="快讯">
      <span class="tick-tag">快 讯</span>
      <div class="tick-window">
        <div class="tick-track">
          <span v-for="(item, i) in loop" :key="`t${i}`" class="tick-item">
            <em>{{ item.time }}</em>{{ item.name }}<b>负向 {{ item.neg }}</b>
          </span>
        </div>
      </div>
    </section>

    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="!data" class="empty">加载中…</p>

    <template v-else-if="data">
      <!-- 一、关键指标 -->
      <section class="grid grid-4">
        <div v-for="kpi in kpis" :key="kpi.label" class="card metric">
          <span class="metric-label">{{ kpi.label }}</span>
          <strong>{{ kpi.value }}</strong>
          <span class="metric-sub">{{ kpi.sub }}</span>
        </div>
      </section>

      <!-- 编者按：本期最该知道的三件事 -->
      <section v-if="digest.length" class="digest">
        <div class="digest-rail"><span>编 者 按</span></div>
        <div class="digest-body">
          <p v-for="(item, index) in digest" :key="index">
            <b>{{ String(index + 1).padStart(2, '0') }}</b>{{ item }}
          </p>
        </div>
      </section>

      <!-- 二、处理流水线 -->
      <section class="card pipeline-card">
        <div class="section-head">
          <div>
            <h2>一条帖子要经过的七个环节</h2>
            <p>下面每个数字都是当前数据库里的真实处理量，不是示意值</p>
          </div>
          <span class="stamp">更新于 {{ clock(data.generatedAt) }}</span>
        </div>

        <div class="pipeline">
          <div v-for="(stage, index) in data.stages" :key="stage.key" class="stage">
            <div class="stage-top">
              <span class="stage-index">{{ index + 1 }}</span>
              <span class="stage-name">{{ stage.name }}</span>
            </div>
            <p class="stage-value">{{ stage.value }}<small>{{ stage.unit }}</small></p>
            <p class="stage-detail">{{ stage.detail }}</p>
          </div>
        </div>
      </section>

      <!-- 三、情感判定路径 + 极性 -->
      <section class="grid grid-2">
        <div class="card">
          <div class="section-head">
            <div>
              <h3>情感判定是怎么走的</h3>
              <p>规则通道先判，命中不足或置信度低才升级给大模型</p>
            </div>
          </div>
          <div class="path-bar">
            <span v-for="seg in pathSegments" :key="seg.key" class="seg"
                  :class="seg.key" :style="{ width: seg.width }" :title="`${seg.name}：${seg.value} 条`"></span>
          </div>
          <ul class="legend">
            <li v-for="seg in pathSegments" :key="seg.key">
              <i :class="seg.key"></i>
              <span class="legend-name">{{ seg.name }}</span>
              <strong>{{ seg.value }}</strong>
              <span class="legend-pct">{{ seg.pct }}</span>
            </li>
          </ul>
          <p class="note">{{ cascadeNote }}</p>
          <ul class="rules">
            <li><span>直出</span>词典命中 ≥ 2 个且置信度 ≥ 0.4，规则通道直接给出结论</li>
            <li><span>升级</span>命中不足或置信度 &lt; 0.4，转大模型复核并记录判定理由</li>
            <li><span>降级</span>无密钥或调用超时，保留规则结论并标记为低置信，不阻塞链路</li>
          </ul>
        </div>

        <div class="card">
          <div class="section-head">
            <div>
              <h3>情感极性分布</h3>
              <p>全部已判定帖子的正 / 中 / 负构成</p>
            </div>
          </div>
          <div class="donut-wrap">
            <div class="donut" :style="{ background: donutGradient }">
              <div class="donut-hole">
                <strong class="tnum">{{ donutTotal }}</strong>
                <span>条已判定</span>
              </div>
            </div>
            <ul class="donut-legend">
              <li v-for="seg in donutSegs" :key="seg.name">
                <i :style="{ background: seg.color }"></i>
                <span>{{ seg.name }}</span>
                <em class="tnum">{{ seg.value }}</em>
                <small class="tnum">{{ seg.pct }}%</small>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <!-- 四、趋势 + 来源 -->
      <section class="grid grid-2">
        <div class="card">
          <div class="section-head">
            <div>
              <h3>近 24 小时全网发帖量</h3>
              <p>按小时聚合，反映语料在时间轴上的真实分布</p>
            </div>
          </div>
          <div ref="trendEl" class="chart"></div>
        </div>

        <div class="card">
          <div class="section-head">
            <div>
              <h3>数据来源构成</h3>
              <p>演示库导入了 {{ data.stages[0].value }} 条公开语料帖子</p>
            </div>
          </div>
          <ul class="source-list">
            <li v-for="item in data.platforms" :key="item.platform">
              <span class="source-name">{{ item.platform }}</span>
              <span class="source-track"><i :style="{ width: platformPct(item.postCount) }"></i></span>
              <strong>{{ item.postCount }}</strong>
            </li>
          </ul>
          <p class="note">语料来源：weibo_senti_100k 公开微博情感数据集（抽样 2 万条，保留与话题相关的真实帖子）。</p>
        </div>
      </section>

      <!-- 五、离线评测 -->
      <section class="card">
        <div class="section-head">
          <div>
            <h3>算法离线评测</h3>
            <p>在 12 万条公开语料上的实测结果，由独立评测脚本产出，不是估算</p>
          </div>
          <span class="stamp">数据集 {{ evalData.dataset || '—' }}</span>
        </div>
        <div v-if="evalData.available" class="eval-grid">
          <div v-for="item in evalItems" :key="item.label" class="eval-item">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.sub }}</small>
          </div>
        </div>
        <ul class="eval-notes">
          <li>规则通道对中性文本几乎不命中，因此 91.9% 的帖子会升级到大模型通道，这正是设计级联的原因。</li>
          <li>非中性文本上的二分类准确率 66.5%，其中负类召回偏低（38.1%），说明网络流行语与反讽仍是难点。</li>
          <li>纯自动聚类在通用语料上碎片率 98.2%，因此演示库改用关键词播种冷启动，报告第 5 章如实讨论。</li>
        </ul>
      </section>

      <!-- 六、分工 -->
      <section class="card">
        <div class="section-head">
          <div>
            <h3>四个人的分工</h3>
            <p>课程项目四人协作，各自负责一个可独立验收的模块</p>
          </div>
        </div>
        <div class="roles">
          <div v-for="role in roles" :key="role.name" class="role">
            <span class="role-tag">{{ role.tag }}</span>
            <strong>{{ role.name }}</strong>
            <p>{{ role.scope }}</p>
            <div class="role-tags">
              <span v-for="tag in role.tags" :key="tag">{{ tag }}</span>
            </div>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { alerts as fetchAlerts, evaluation, pipeline, ranking } from '../api'

const data = ref(null)
const evalData = ref({})
const headlines = ref([])
const rankList = ref([])
const loop = computed(() => headlines.value.length ? [...headlines.value, ...headlines.value] : [])
const loading = ref(false)
const error = ref('')
const trendEl = ref(null)
let trendChart

/* 极性环：纯 CSS 锥形渐变，不依赖图表库，印刷味更足 */
const donutSegs = computed(() => {
  const l = data.value?.labels || {}
  const items = [
    { name: '正向', value: l.POS || 0, color: '#17160f' },
    { name: '中性', value: l.NEU || 0, color: '#c0b9a8' },
    { name: '负向', value: l.NEG || 0, color: '#a63d2f' }
  ]
  const total = items.reduce((sum, item) => sum + item.value, 0) || 1
  return items.map(item => ({ ...item, pct: (item.value / total * 100).toFixed(1) }))
})
const donutTotal = computed(() => donutSegs.value.reduce((sum, item) => sum + item.value, 0).toLocaleString())
const donutGradient = computed(() => {
  const total = donutSegs.value.reduce((sum, item) => sum + item.value, 0) || 1
  let cursor = 0
  const stops = donutSegs.value.map(item => {
    const from = cursor
    cursor += (item.value / total) * 360
    return `${item.color} ${from.toFixed(2)}deg ${cursor.toFixed(2)}deg`
  })
  return `conic-gradient(from -90deg, ${stops.join(', ')})`
})

const clock = value => value ? value.replace('T', ' ').slice(0, 16) : '—'

/* 本期提要：像报纸编者按，把三件最该知道的事写成三句话 */
const digest = computed(() => {
  const d = data.value
  if (!d) return []
  const top = rankList.value[0]
  const posts24h = d.hourly.reduce((sum, item) => sum + item.postCount, 0)
  const alertRuns = d.stages.find(item => item.key === 'alert')?.value
  const ev = evalData.value?.sentiment || {}
  const items = []
  if (top) {
    items.push(`今天最热的一条是「${top.name}」，热度 ${Number(top.heat).toFixed(1)}，`
      + `已有 ${top.postCount} 条帖子参与讨论，负向占比 ${Math.round((top.negRatio || 0) * 100)}%，是目前唯一需要盯住的苗头。`)
  }
  items.push(`过去 24 小时全站入库 ${posts24h} 条，经过七道环节之后，巡检跑了 ${alertRuns || '—'} 次，`
    + `落成 ${headlines.value.length || 0} 条预警，其中未读的都压在预警中心等处理。`)
  if (ev.needLlmRatio) {
    items.push(`情感判定并不轻松：${(ev.needLlmRatio * 100).toFixed(1)}% 的帖子规则认不出来，只能送大模型，`
      + `离线 macro F1 只有 ${ev.macroF1}。规则负责快，模型负责准，这也是级联存在的理由。`)
  }
  return items
})

const kpis = computed(() => {
  const d = data.value
  if (!d) return []
  const posts24h = d.hourly.reduce((sum, item) => sum + item.postCount, 0)
  const active = d.stages.find(item => item.key === 'cluster')
  const judged = d.sentiment.total
  return [
    { label: '累计入库帖子', value: d.stages[0].value, sub: `${d.platforms.length} 个平台 · ${d.keywordCount} 个话题关键词` },
    { label: '近 24 小时帖子', value: posts24h, sub: '按发布时间统计' },
    { label: '活跃话题', value: active ? active.value : 0, sub: '状态为 ACTIVE 的话题' },
    { label: '已判定情感', value: judged, sub: `覆盖 ${d.sentiment.total ? Math.round(judged / d.stages[0].value * 100) : 0}% 的帖子` }
  ]
})

const pathSegments = computed(() => {
  const s = data.value?.sentiment
  if (!s) return []
  const total = Math.max(s.total, 1)
  const raw = [
    { key: 'rule-high', name: '规则直判（高置信）', value: s.ruleHigh },
    { key: 'rule-low', name: '规则判定（低置信）', value: s.ruleLow },
    { key: 'llm', name: '大模型判定', value: s.llm }
  ]
  return raw.map(item => ({
    ...item,
    width: `${(item.value / total) * 100}%`,
    pct: `${((item.value / total) * 100).toFixed(1)}%`
  }))
})

const cascadeNote = computed(() => {
  const s = data.value?.sentiment
  if (!s) return ''
  if (!s.llm) {
    return `当前未配置大模型密钥，低置信帖子按“规则降级”处理并标记为 LOW，共 ${s.ruleLow} 条；配置密钥后这部分会自动转由大模型判定。`
  }
  return `其中 ${s.llm} 条由大模型兜底判定，${s.ruleLow} 条规则低置信结果仍被保留。`
})

const platformPct = value => {
  const total = data.value?.stages?.[0]?.value || 1
  return `${Math.max(2, (value / total) * 100)}%`
}

const evalItems = computed(() => {
  const e = evalData.value
  if (!e.available) return []
  const s = e.sentiment || {}
  const c = e.cluster || {}
  return [
    { label: '评测语料规模', value: Number(e.sample).toLocaleString(), sub: '条微博正文' },
    { label: '非中性覆盖率', value: `${(s.nonNeuRatio * 100).toFixed(1)}%`, sub: '规则通道能判出的比例' },
    { label: '非中性准确率', value: `${(s.binaryAccuracyOnNonNeu * 100).toFixed(1)}%`, sub: '正负二分类' },
    { label: '宏平均 F1', value: (s.macroF1 * 100).toFixed(2), sub: '正类 74.8 / 负类 50.2' },
    { label: '需转大模型', value: `${(s.needLlmRatio * 100).toFixed(1)}%`, sub: '低置信升级比例' },
    { label: '聚类碎片率', value: `${(c.fragmentRatio * 100).toFixed(1)}%`, sub: `2 万条样本，${c.publishedClusters} 个可用簇` }
  ]
})

const roles = [
  { tag: 'A', name: '总体设计与集成', scope: '数据库设计、服务编排、采集清洗去重、接口契约与交接包。',
    tags: ['8 张表', 'Docker 编排', 'SimHash 去重', '接口契约'] },
  { tag: 'B', name: '聚类与热度算法', scope: '话题聚类、关键词权重、热度三因子模型与规模压测。',
    tags: ['θ=0.6 聚类', '24h 半衰期', '10 万条压测'] },
  { tag: 'C', name: '情感分析与评测', scope: '规则词典、大模型级联、降级策略与人工评测集。',
    tags: ['规则+LLM 级联', '置信度 0.4', '7 条用例'] },
  { tag: 'D', name: '前端与预警', scope: '四个业务页面、预警规则与巡检、图表可视化。',
    tags: ['Vue 3 + ECharts', '三条件预警', '整点巡检'] }
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [pipelineData, evalResult, alertData, rankData] = await Promise.all([
      pipeline(),
      evaluation().catch(() => ({})),
      fetchAlerts().catch(() => []),
      ranking().catch(() => [])
    ])
    data.value = pipelineData
    evalData.value = evalResult || {}
    rankList.value = Array.isArray(rankData) ? rankData : []
    headlines.value = (Array.isArray(alertData) ? alertData : []).slice(0, 7).map(item => ({
      time: String(item.triggerTime || '').replace('T', ' ').slice(11, 16) || '—',
      name: item.topicName || `#${item.recordId}`,
      neg: `${Math.round((item.negRatio || 0) * 100)}%`
    }))
    await nextTick()
    renderCharts()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  if (!data.value || !trendEl.value) return
  trendChart?.dispose()

  const hours = data.value.hourly
  trendChart = echarts.init(trendEl.value, null, { renderer: 'svg' })
  trendChart.setOption({
    animation: false,
    grid: { top: 18, right: 12, bottom: 26, left: 40 },
    tooltip: { trigger: 'axis', formatter: params => `${params[0].name}<br/>帖子 ${params[0].value} 条` },
    xAxis: {
      type: 'category',
      data: hours.map(item => (item.hour || '').slice(11, 16)),
      axisLine: { lineStyle: { color: '#d9d3c4' } },
      axisTick: { show: true, lineStyle: { color: '#d9d3c4' }, length: 4 },
      axisLabel: { color: '#8c8676', fontSize: 9.5, interval: 2 }
    },
    yAxis: {
      type: 'value', minInterval: 1,
      splitLine: { lineStyle: { color: '#ebe6da' } },
      axisLabel: { color: '#8c8676', fontSize: 9.5 },
      axisLine: { show: false }
    },
    series: [{
      type: 'line', smooth: false, symbol: 'none',
      data: hours.map(item => item.postCount),
      lineStyle: { color: '#17160f', width: 1.1 },
      areaStyle: { color: 'rgba(23,22,15,.05)' }
    }]
  })
}

function resizeCharts() {
  trendChart?.resize()
}

window.addEventListener('resize', resizeCharts)
onMounted(load)
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  trendChart?.dispose()
})
</script>

<style scoped>
/* 编者按：左边竖排小标，右边三段短评 */
.digest { display: grid; grid-template-columns: 64px 1fr; gap: 30px; }
.digest-rail { display: flex; align-items: flex-start; padding-left: 16px; border-left: 1px solid var(--line); }
.digest-rail span {
  writing-mode: vertical-rl;
  font-family: var(--serif);
  font-size: 12.5px;
  letter-spacing: .38em;
  color: var(--ink-3);
}
.digest-body p {
  margin: 0;
  font-family: var(--serif);
  font-size: 15px;
  line-height: 2.05;
  text-align: justify;
  color: var(--ink-2);
  text-indent: 0;
}
.digest-body p + p { margin-top: 14px; }
.digest-body b {
  margin-right: 12px;
  font-family: var(--num);
  font-weight: 400;
  font-size: 11px;
  letter-spacing: .1em;
  color: var(--neg);
}

/* 极性环：CSS 锥形渐变 + 中间挖孔 */
.donut-wrap { display: flex; align-items: center; gap: 40px; padding: 26px 0 10px; }
.donut {
  position: relative; flex: none;
  width: 152px; height: 152px; border-radius: 50%;
}
.donut::after {
  content: ""; position: absolute; inset: 0; border-radius: 50%;
  box-shadow: inset 0 0 0 1px rgba(23, 22, 15, .08);
}
.donut-hole {
  position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  width: 104px; height: 104px; border-radius: 50%;
  background: var(--paper);
}
.donut-hole strong { font-family: var(--num); font-size: 21px; font-weight: 400; letter-spacing: .02em; color: var(--ink); }
.donut-hole span { margin-top: 5px; font-size: 10px; letter-spacing: .14em; color: var(--ink-3); }
.donut-legend { list-style: none; margin: 0; padding: 0; flex: 1; }
.donut-legend li {
  display: flex; align-items: baseline; gap: 9px;
  padding: 9px 0; border-bottom: 1px solid var(--line-soft);
  font-size: 12px; color: var(--ink-2);
}
.donut-legend li:last-child { border-bottom: 0; }
.donut-legend i { width: 8px; height: 8px; }
.donut-legend em { margin-left: auto; font-family: var(--num); font-style: normal; font-size: 14px; color: var(--ink); }
.donut-legend small { width: 46px; text-align: right; font-family: var(--num); font-size: 11.5px; color: var(--ink-3); }

/* 头版快讯条：左边一个朱红小标签，右边文字自己往前爬 */
.ticker {
  display: flex;
  align-items: stretch;
  border-top: 1px solid var(--rule-dark);
  border-bottom: 1px solid var(--line);
}
.tick-tag {
  flex: none;
  display: grid;
  place-items: center;
  padding-right: 15px;
  margin-right: 15px;
  border-right: 1px solid var(--line);
  color: var(--neg);
  font-size: 11px;
  letter-spacing: .3em;
  text-indent: .3em;
}
.tick-window { flex: 1; overflow: hidden; }
.tick-track {
  display: flex;
  padding: 11px 0;
  width: max-content;
  animation: tick-scroll 58s linear infinite;
}
.ticker:hover .tick-track { animation-play-state: paused; }
@keyframes tick-scroll {
  from { transform: translateX(0); }
  to { transform: translateX(-50%); }
}
.tick-item {
  margin-right: 54px;
  font-size: 11.5px;
  letter-spacing: .04em;
  color: var(--ink-2);
  white-space: nowrap;
}
.tick-item em {
  margin-right: 9px;
  font-family: var(--num);
  font-style: normal;
  font-size: 10.5px;
  color: var(--ink-3);
}
.tick-item b { margin-left: 7px; font-weight: 400; color: var(--neg); }

.pipeline-card { margin-top: 0; }
.stamp { font-size: 10px; letter-spacing: .14em; color: var(--ink-3); white-space: nowrap; padding-top: 2px; }

/* 七个环节：不再套小卡片，靠竖细线分栏 */
.pipeline { display: grid; grid-template-columns: repeat(7, 1fr); padding-top: 24px; }
.stage { padding: 0 16px; border-left: 1px solid var(--line); }
.stage:first-child { padding-left: 0; border-left: 0; }
.stage-top { display: flex; align-items: baseline; gap: 8px; }
.stage-index { font-family: var(--num); font-size: 11px; color: var(--ink-3); }
.stage-name { font-size: 11px; font-weight: 500; letter-spacing: .1em; color: var(--ink-2); }
.stage-value {
  margin: 14px 0 6px; font-family: var(--num); font-size: 22px; font-weight: 400;
  font-variant-numeric: tabular-nums; line-height: 1.1;
}
.stage-value small { margin-left: 5px; font-size: 11px; letter-spacing: .02em; color: var(--ink-3); }
.stage-detail { margin: 0; font-size: 10px; line-height: 1.7; color: var(--ink-3); }

.path-bar { display: flex; height: 6px; margin-top: 26px; background: #eeeade; }
.path-bar .seg { height: 100%; transition: width .4s; }
.seg.rule-high, .legend i.rule-high { background: #17160f; }
.seg.rule-low, .legend i.rule-low { background: #b6af9f; }
.seg.llm, .legend i.llm { background: #4e6b52; }
.legend { display: flex; flex-wrap: wrap; gap: 9px 26px; margin: 16px 0 0; padding: 0; list-style: none; }
.legend li { display: flex; align-items: baseline; gap: 7px; font-size: 10px; letter-spacing: .1em; color: var(--ink-3); }
.legend i { width: 7px; height: 7px; }
.legend-name { color: var(--ink-2); }
.legend strong { font-family: var(--num); font-size: 13px; font-weight: 400; color: var(--ink); font-variant-numeric: tabular-nums; }
.legend-pct { font-size: 9.5px; }

.note {
  margin: 22px 0 0; padding-top: 14px; border-top: 1px solid var(--line);
  font-size: 10.5px; line-height: 1.9; color: var(--ink-3); letter-spacing: .02em;
}
.rules { display: flex; flex-direction: column; gap: 10px; margin: 18px 0 0; padding: 0; list-style: none; }
.rules li { display: flex; align-items: flex-start; gap: 10px; font-size: 11px; line-height: 1.8; color: var(--ink-2); }
.rules span { flex: none; color: var(--neg); font-size: 9.5px; letter-spacing: .14em; }

.chart { height: 238px; }
.chart-sm { height: 238px; }

.source-list { margin: 18px 0 0; padding: 0; list-style: none; }
.source-list li {
  display: flex; align-items: center; gap: 12px; padding: 11px 0;
  border-bottom: 1px solid var(--line-soft); font-size: 11.5px;
}
.source-list li:last-child { border-bottom: 0; }
.source-name { width: 84px; color: var(--ink-2); letter-spacing: .06em; }
.source-track { flex: 1; height: 2px; background: #eeeade; }
.source-track i { display: block; height: 100%; background: var(--ink); }
.source-list strong {
  width: 56px; font-family: var(--num); font-size: 13px; font-weight: 400;
  text-align: right; font-variant-numeric: tabular-nums;
}

.eval-grid { display: grid; grid-template-columns: repeat(6, 1fr); padding-top: 18px; }
.eval-item { display: flex; flex-direction: column; gap: 7px; padding: 0 22px; }
.eval-item:first-child { padding-left: 0; }
.eval-item + .eval-item { border-left: 1px solid var(--line); }
.eval-item span { font-size: 9.5px; letter-spacing: .18em; color: var(--ink-3); }
.eval-item strong {
  font-family: var(--num); font-size: 24px; font-weight: 400; line-height: 1;
  color: var(--ink); font-variant-numeric: tabular-nums;
}
.eval-item small { font-size: 10px; line-height: 1.7; color: var(--ink-3); }
.eval-notes {
  display: flex; flex-wrap: wrap; gap: 30px; margin: 24px 0 0; padding: 16px 0 0;
  border-top: 1px solid var(--line); list-style: none;
}
.eval-notes li { flex: 1; min-width: 240px; font-size: 11px; line-height: 1.9; color: var(--ink-2); }

.roles { display: grid; grid-template-columns: repeat(4, 1fr); padding-top: 22px; }
.role { padding: 0 26px; }
.role:first-child { padding-left: 0; }
.role + .role { border-left: 1px solid var(--line); }
.role-tag { display: block; margin-bottom: 12px; font-family: var(--num); font-size: 11px; color: var(--ink-3); }
.role strong { display: block; font-size: 13px; font-weight: 500; letter-spacing: .06em; }
.role p { margin: 9px 0 16px; font-size: 11px; line-height: 1.85; color: var(--ink-3); }
.role-tags { display: flex; flex-wrap: wrap; gap: 8px 14px; }
.role-tags span {
  font-size: 9.5px; letter-spacing: .1em; color: var(--ink-3);
  border-bottom: 1px dotted var(--line); padding-bottom: 2px;
}

@media (max-width: 1180px) {
  .eval-grid { grid-template-columns: repeat(3, 1fr); row-gap: 26px; }
  .eval-item:nth-child(4) { padding-left: 0; border-left: 0; }
  .roles { grid-template-columns: repeat(2, 1fr); row-gap: 28px; }
  .role:nth-child(3) { padding-left: 0; border-left: 0; }
}
@media (max-width: 900px) {
  .pipeline { grid-template-columns: repeat(2, 1fr); row-gap: 28px; }
  .stage:nth-child(odd) { padding-left: 0; border-left: 0; }
}
@media (max-width: 760px) {
  .eval-grid { grid-template-columns: repeat(2, 1fr); }
  .roles { grid-template-columns: 1fr; }
  .role { padding: 0; border-left: 0 !important; }
  .role + .role { margin-top: 26px; padding-top: 26px; border-top: 1px solid var(--line); }
}
</style>
