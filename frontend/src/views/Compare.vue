<template>
  <div>
    <section class="card">
      <div class="section-head">
        <div>
          <h3>选择要对比的话题</h3>
          <p>最多同时对比 4 个，数据来自各话题的真实明细</p>
        </div>
        <span class="stamp">已选 {{ selected.length }} / 4</span>
      </div>
      <div class="chips">
        <button v-for="topic in topics" :key="topic.topicId" class="chip"
                :class="{ on: selected.includes(topic.topicId) }" @click="toggle(topic.topicId)">
          {{ topic.name }}
        </button>
      </div>
    </section>

    <!-- 热度刻度：把几个话题放在同一把尺子上比 -->
    <section v-if="rows.length" class="ruler">
      <div class="ruler-head">
        <div><h3>热度刻度</h3><p>同一条 0–100 的轴，越靠右越热</p></div>
      </div>
      <div class="axis">
        <span class="axis-line"></span>
        <span v-for="n in [0, 25, 50, 75, 100]" :key="n" class="axis-tick" :style="{ left: `${n}%` }">
          <em>{{ n }}</em>
        </span>
        <span v-for="(row, index) in rows" :key="row.topicId" class="mark"
              :class="{ below: index % 2 === 1 }"
              :style="{ left: `${Math.min(96, Math.max(2, row.heat))}%`, animationDelay: `${index * .16}s` }">
          <i></i>
          <em class="num-mark">{{ row.heat.toFixed(1) }}</em>
        </span>
      </div>
      <div class="ruler-legend">
        <span v-for="(row, index) in rows" :key="row.topicId" class="lg">
          <i></i><b>{{ String(index + 1).padStart(2, '0') }}</b>{{ row.name }}
        </span>
      </div>
    </section>

    <p v-if="error" class="error">{{ error }}</p>

    <!-- 两两对决：只有两个话题时，做成左右对位的 VS 栏 -->
    <section v-if="versusMetrics.length" class="versus">
      <div class="vs-top">
        <div class="vs-side">
          <span class="vs-tag">A</span>
          <h3>{{ rows[0].name }}</h3>
        </div>
        <span class="vs-badge">VS</span>
        <div class="vs-side right">
          <span class="vs-tag">B</span>
          <h3>{{ rows[1].name }}</h3>
        </div>
      </div>
      <ul class="vs-metrics">
        <li v-for="m in versusMetrics" :key="m.label">
          <span class="v a tnum" :class="{ win: m.aWin, bad: m.worse && m.aWin }">{{ m.a }}</span>
          <span class="lbl">{{ m.label }}</span>
          <span class="v b tnum" :class="{ win: m.bWin, bad: m.worse && m.bWin }">{{ m.b }}</span>
        </li>
      </ul>
    </section>

    <template v-if="details.length">
      <section class="card">
        <div class="section-head">
          <div><h3>关键指标对照</h3><p>峰值时段取近 24 小时内发帖最多的一小时</p></div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>话题</th><th class="num">热度</th><th class="num">帖子数</th>
                <th class="num">正向</th><th class="num">中性</th><th class="num">负向</th>
                <th>峰值时段</th><th>关联预警</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.topicId">
                <td>
                  <RouterLink class="topic-link" :to="`/topics/${row.topicId}`">{{ row.name }}</RouterLink>
                </td>
                <td class="num tnum">{{ row.heat.toFixed(1) }}</td>
                <td class="num tnum">{{ row.postCount }}</td>
                <td class="num pos">{{ pct(row.posRatio) }}</td>
                <td class="num muted">{{ pct(row.neuRatio) }}</td>
                <td class="num neg">{{ pct(row.negRatio) }}</td>
                <td class="tnum">{{ row.peakHour }}</td>
                <td class="tnum">{{ row.alertCount }} 条</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="card">
        <div class="section-head">
          <div><h3>近 24 小时发帖走势对照</h3><p>多条曲线共用同一时间轴，可直接比较活跃时段</p></div>
        </div>
        <div ref="trendEl" class="chart"></div>
      </section>

      <section class="card">
        <div class="section-head">
          <div><h3>热度与情感构成</h3><p>左轴为热度，右轴为帖子数；下方为极性占比堆叠</p></div>
        </div>
        <div ref="barEl" class="chart"></div>
      </section>
    </template>
    <p v-else-if="!loading" class="empty">点选上方话题开始对比</p>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { ranking, topicDetail } from '../api'

const topics = ref([])
const selected = ref([])
const details = ref([])
const loading = ref(false)
const error = ref('')
const trendEl = ref(null)
const barEl = ref(null)
const colors = ['#17160f', '#6b7256', '#8f6226', '#a63d2f']
let trendChart
let barChart

const pct = value => `${((value || 0) * 100).toFixed(0)}%`

/* 只选两个话题时，逐项摆成对位，谁高谁低一眼能看出来 */
const versusMetrics = computed(() => {
  if (details.value.length !== 2) return []
  const [a, b] = rows.value
  if (!a || !b) return []
  const items = [
    { label: '热度', va: a.heat, vb: b.heat, a: a.heat.toFixed(1), b: b.heat.toFixed(1) },
    { label: '帖子数', va: a.postCount, vb: b.postCount, a: String(a.postCount), b: String(b.postCount) },
    { label: '正向占比', va: a.posRatio, vb: b.posRatio, a: pct(a.posRatio), b: pct(b.posRatio) },
    { label: '负向占比', va: a.negRatio, vb: b.negRatio, a: pct(a.negRatio), b: pct(b.negRatio), worse: true },
    { label: '峰值帖子', va: a.peakCount, vb: b.peakCount, a: String(a.peakCount), b: String(b.peakCount) }
  ]
  return items.map(item => ({ ...item, aWin: item.va > item.vb, bWin: item.vb > item.va }))
})

const rows = computed(() => details.value.map(item => {
  const peak = item.trend.reduce((best, cur) => cur.postCount > best.postCount ? cur : best,
    { postCount: -1, hour: '' })
  const pos = item.topic.posRatio || 0
  const neg = item.topic.negRatio || 0
  return {
    topicId: item.topic.topicId,
    name: item.topic.name,
    heat: item.topic.heat,
    postCount: item.topic.postCount,
    posRatio: pos,
    negRatio: neg,
    neuRatio: Math.max(0, 1 - pos - neg),
    peakHour: peak.hour ? `${peak.hour.slice(5, 10)} ${peak.hour.slice(11, 16)} · ${peak.postCount} 条` : '—',
    peakCount: peak.postCount,
    alertCount: item.alerts.length
  }
}))

function toggle(id) {
  if (selected.value.includes(id)) {
    selected.value = selected.value.filter(item => item !== id)
  } else if (selected.value.length < 4) {
    selected.value = [...selected.value, id]
  }
  load()
}

async function load() {
  if (!selected.value.length) {
    details.value = []
    return
  }
  loading.value = true
  error.value = ''
  try {
    details.value = await Promise.all(selected.value.map(id => topicDetail(id)))
    await nextTick()
    render()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function render() {
  if (!trendEl.value || !barEl.value || !details.value.length) return
  trendChart?.dispose()
  barChart?.dispose()

  const names = details.value.map(item => item.topic.name)
  const hours = details.value[0].trend.map(item => item.hour.slice(11, 16))

  trendChart = echarts.init(trendEl.value, null, { renderer: 'svg' })
  trendChart.setOption({
    animation: false,
    color: colors,
    grid: { top: 34, right: 16, bottom: 28, left: 40 },
    legend: { top: 0, icon: 'rect', itemWidth: 12, itemHeight: 2, textStyle: { color: '#443f35', fontSize: 11 } },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category', data: hours,
      axisLine: { lineStyle: { color: '#d9d3c4' } }, axisTick: { show: false },
      axisLabel: { color: '#8c8676', interval: 2 }
    },
    yAxis: {
      type: 'value', minInterval: 1,
      splitLine: { lineStyle: { color: '#e8e3d7' } }, axisLabel: { color: '#8c8676' }
    },
    series: details.value.map(item => ({
      name: item.topic.name, type: 'line', smooth: true, symbol: 'none',
      lineStyle: { width: 1.8 },
      data: item.trend.map(point => point.postCount)
    }))
  })

  const pos = details.value.map(item => Number(((item.topic.posRatio || 0) * 100).toFixed(1)))
  const neg = details.value.map(item => Number(((item.topic.negRatio || 0) * 100).toFixed(1)))
  const neu = details.value.map((item, index) =>
    Number(Math.max(0, 100 - pos[index] - neg[index]).toFixed(1)))

  barChart = echarts.init(barEl.value, null, { renderer: 'svg' })
  barChart.setOption({
    animation: false,
    color: ['#17160f', '#a8a192', '#3f6b4a', '#a8a192', '#a63d2f'],
    grid: [
      { top: 34, right: 46, bottom: '58%', left: 46 },
      { top: '58%', right: 46, bottom: 40, left: 46 }
    ],
    legend: { top: 0, data: ['热度', '帖子数'], textStyle: { color: '#443f35', fontSize: 11 } },
    tooltip: { trigger: 'axis' },
    xAxis: [
      { gridIndex: 0, type: 'category', data: names, axisLabel: { color: '#443f35' }, axisTick: { show: false } },
      { gridIndex: 1, type: 'category', data: names, axisLabel: { color: '#443f35' }, axisTick: { show: false } }
    ],
    yAxis: [
      { gridIndex: 0, type: 'value', max: 100, name: '热度', splitLine: { lineStyle: { color: '#e8e3d7' } } },
      { gridIndex: 0, type: 'value', name: '帖子数', splitLine: { show: false } },
      { gridIndex: 1, type: 'value', max: 100, name: '占比 %', splitLine: { lineStyle: { color: '#e8e3d7' } } }
    ],
    series: [
      { name: '热度', type: 'bar', xAxisIndex: 0, yAxisIndex: 0, barWidth: 22,
        itemStyle: { color: '#17160f' }, data: details.value.map(item => Number(item.topic.heat.toFixed(1))) },
      { name: '帖子数', type: 'bar', xAxisIndex: 0, yAxisIndex: 1, barWidth: 22,
        itemStyle: { color: '#a8a192' }, data: details.value.map(item => item.topic.postCount) },
      { name: '正向', type: 'bar', stack: 'mix', xAxisIndex: 1, yAxisIndex: 2,
        itemStyle: { color: '#3f6b4a' }, data: pos },
      { name: '中性', type: 'bar', stack: 'mix', xAxisIndex: 1, yAxisIndex: 2,
        itemStyle: { color: '#d9d3c4' }, data: neu },
      { name: '负向', type: 'bar', stack: 'mix', xAxisIndex: 1, yAxisIndex: 2,
        itemStyle: { color: '#a63d2f' }, data: neg }
    ]
  })
}

function resize() {
  trendChart?.resize()
  barChart?.resize()
}

window.addEventListener('resize', resize)
onMounted(async () => {
  try {
    topics.value = await ranking()
    selected.value = topics.value.slice(0, 2).map(item => item.topicId)
    await load()
  } catch (e) {
    error.value = e.message
  }
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  trendChart?.dispose()
  barChart?.dispose()
})
</script>

<style scoped>
/* 两两对决 */
.versus { padding: 4px 0 0; }
.vs-top {
  display: grid; grid-template-columns: 1fr 58px 1fr;
  align-items: center; gap: 22px;
  padding-bottom: 20px; border-bottom: 1px solid var(--line);
}
.vs-side { display: flex; align-items: baseline; gap: 12px; }
.vs-side.right { justify-content: flex-end; text-align: right; }
.vs-tag {
  font-family: var(--num); font-size: 10.5px; letter-spacing: .18em;
  color: var(--neg);
}
.vs-side h3 {
  margin: 0; font-family: var(--serif); font-size: 16px; font-weight: 400;
  line-height: 1.5; color: var(--ink);
}
.vs-badge {
  justify-self: center;
  display: grid; place-items: center;
  width: 44px; height: 44px; border: 1px solid var(--ink); border-radius: 50%;
  font-family: var(--serif); font-size: 12px; letter-spacing: .1em; color: var(--ink);
}
.vs-metrics { list-style: none; margin: 0; padding: 0; }
.vs-metrics li {
  display: grid; grid-template-columns: 1fr 132px 1fr;
  align-items: center; padding: 11px 0;
  border-bottom: 1px solid var(--line-soft);
}
.vs-metrics .v { font-size: 17px; letter-spacing: .02em; color: var(--ink-3); }
.vs-metrics .v.a { text-align: right; }
.vs-metrics .v.b { text-align: left; }
.vs-metrics .v.win { color: var(--ink); }
.vs-metrics .v.bad { color: var(--neg); }
.vs-metrics .lbl {
  text-align: center; font-size: 10.5px; letter-spacing: .22em; color: var(--ink-3);
}

/* 刻度尺：一条轴线，几个三角标记依次落下 */
.ruler { padding-bottom: 10px; }
.ruler-head { padding-bottom: 12px; border-bottom: 1px solid var(--rule-dark); }
.ruler-head h3 { margin: 0; font-size: 14px; font-weight: 500; letter-spacing: .1em; }
.ruler-head p { margin: 7px 0 0; font-size: 11px; color: var(--ink-3); }
.axis { position: relative; height: 122px; margin-top: 30px; }
.axis-line { position: absolute; left: 0; right: 0; top: 58px; height: 1px; background: var(--ink); }
.axis-tick { position: absolute; top: 52px; width: 1px; height: 13px; background: var(--line); }
.axis-tick em {
  position: absolute; top: 17px; left: 50%; transform: translateX(-50%);
  font-family: var(--num); font-style: normal; font-size: 10px; color: var(--ink-3);
}
.mark {
  position: absolute; top: 58px; transform: translateX(-50%);
  display: flex; flex-direction: column; align-items: center;
}
@keyframes mark-in {
  from { opacity: 0; transform: translate(-50%, -14px); }
  to { opacity: 1; transform: translate(-50%, 0); }
}
.mark i {
  order: 2; width: 9px; height: 9px; margin-top: -4px;
  background: var(--neg); border-radius: 50%;
  box-shadow: 0 0 0 3px var(--paper);
}
.mark .num-mark {
  order: 3; margin-top: 9px; font-family: var(--num); font-style: normal;
  font-size: 12px; color: var(--ink);
}
.mark.below { flex-direction: column-reverse; }
.mark.below .num-mark { order: 4; margin-top: 0; margin-bottom: 9px; }

/* 图例：名字放在轴下面，避免几个点挤在一起时文字重叠 */
.ruler-legend { display: flex; flex-wrap: wrap; gap: 8px 30px; margin-top: 10px; }
.lg { display: inline-flex; align-items: baseline; gap: 7px; font-size: 11.5px; color: var(--ink-2); }
.lg i { width: 6px; height: 6px; border-radius: 50%; background: var(--neg); }
.lg b { font-family: var(--num); font-weight: 400; font-size: 10.5px; color: var(--ink-3); }

.chips { display: flex; flex-wrap: wrap; gap: 10px 22px; padding-top: 20px; }
.chip {
  padding: 0 0 4px; border: 0; border-bottom: 1px solid var(--line);
  background: none; cursor: pointer; color: var(--ink-3);
  font-size: 12px; letter-spacing: .06em; transition: .15s;
}
.chip:hover { color: var(--ink); border-bottom-color: var(--ink-2); }
.chip.on { color: var(--ink); border-bottom: 2px solid var(--ink); }
.num { text-align: right; }
.pos { color: var(--pos); }
.neg { color: var(--neg); }
.topic-link { color: var(--ink); text-decoration: none; border-bottom: 1px solid var(--line); }
.chart { height: 300px; padding-top: 12px; }
@media (max-width: 860px) { .chart { height: 260px; } }
</style>
