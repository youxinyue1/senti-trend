<template>
  <div class="sheet">
    <div class="topline">
      <span class="brand">SENTI · TREND　舆情监测系统</span>
      <span class="issue">{{ issueText }}</span>
      <span class="today">{{ todayText }}</span>
    </div>

    <header class="mast">
      <h1>{{ title }}</h1>
      <p class="deck">{{ desc }}</p>
    </header>
    <div class="rule-2"></div>

    <nav class="index" aria-label="版面索引">
      <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="idx-link">
        <span>{{ item.label }}</span>
        <em v-if="item.badge && unread" class="idx-badge">{{ unread > 99 ? '99+' : unread }}</em>
      </RouterLink>
      <span class="idx-status">
        <i :class="healthData.status === 'UP' ? 'ok' : 'warn'"></i>
        {{ healthData.status === 'UP' ? '服务在线' : '连接中' }}
        <span class="gap">·</span>
        <span class="tnum">{{ now }}</span>
      </span>
    </nav>

    <main class="page">
      <RouterView />
    </main>

    <footer class="foot">
      <span>senti-trend　PostgreSQL 16 / Spring Boot 3.3 / FastAPI</span>
      <span>第 {{ pageNo }} 页</span>
    </footer>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { health, unreadCount } from './api'

const route = useRoute()
const unread = ref(0)
const healthData = ref({})
const now = ref('')
let timer
let clock

const navItems = [
  { path: '/', label: '总 览' },
  { path: '/ranking', label: '榜 单' },
  { path: '/compare', label: '对 比' },
  { path: '/posts', label: '帖 子' },
  { path: '/lab', label: '实 验' },
  { path: '/collect', label: '采 集' },
  { path: '/alerts', label: '预 警', badge: true },
  { path: '/rules', label: '规 则' }
]

const pad = value => String(value).padStart(2, '0')

const title = computed(() => route.meta.title || '舆情简报')
const desc = computed(() => route.meta.desc || '全网公开语料 · 规则与大模型级联判定')

const issueText = computed(() => {
  const d = new Date()
  const first = new Date(d.getFullYear(), 0, 1)
  const week = Math.ceil(((d - first) / 86400000 + first.getDay() + 1) / 7)
  return `第 ${String(week).padStart(2, '0')} 期`
})

const pageNo = computed(() => {
  const index = navItems.findIndex(item => item.path === route.path)
  const number = index >= 0 ? index + 1 : navItems.length + 1
  return String(number).padStart(2, '0')
})

const todayText = computed(() => {
  const d = new Date()
  const w = '日一二三四五六'[d.getDay()]
  return `${d.getFullYear()} 年 ${pad(d.getMonth() + 1)} 月 ${pad(d.getDate())} 日　星期${w}`
})

function tick() {
  const d = new Date()
  now.value = `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function loadUnread() {
  try {
    const data = await unreadCount()
    unread.value = data.unreadCount
  } catch {
    // 轮询失败不打断页面操作
  }
}

onMounted(async () => {
  tick()
  clock = window.setInterval(tick, 30000)
  loadUnread()
  timer = window.setInterval(loadUnread, 30000)
  window.addEventListener('alerts-changed', loadUnread)
  try {
    healthData.value = await health()
  } catch {
    healthData.value = { status: 'DOWN' }
  }
})

onBeforeUnmount(() => {
  window.clearInterval(timer)
  window.clearInterval(clock)
  window.removeEventListener('alerts-changed', loadUnread)
})
</script>

<style>
:root {
  --paper: #f6f3ec;
  --bg: #f6f3ec;
  --panel: transparent;
  --ink: #17160f;
  --ink-2: #443f35;
  --ink-3: #8c8676;
  --line: #d9d3c4;
  --line-soft: #e8e3d7;
  --rule-dark: #17160f;
  --warn: #8f6226;
  --radius: 0;

  /* 兼容旧页面里引用的语义变量 */
  --brand: #2f4030;
  --brand-2: #2f4030;
  --brand-soft: #efeee7;
  --pos: #3f6b4a;
  --neg: #a63d2f;
  --neu: #a8a192;

  --serif: "Songti SC", "STSong", "Source Han Serif SC", "Noto Serif CJK SC", "SimSun", serif;
  --sans: "PingFang SC", "HarmonyOS Sans SC", "Source Han Sans SC", "Microsoft YaHei", system-ui, sans-serif;
  --num: "Georgia", "Palatino Linotype", Palatino, serif;

  color: var(--ink);
  background: var(--paper);
  font-family: var(--sans);
  font-synthesis: none;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}

* { box-sizing: border-box; }
body { margin: 0; }

/* 纸纹：一层几乎看不见的噪点，去掉就立刻变“塑料” */
body::after {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 90;
  pointer-events: none;
  opacity: .05;
  mix-blend-mode: multiply;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/></filter><rect width='160' height='160' filter='url(%23n)' opacity='0.55'/></svg>");
}

button, input, select, textarea { font: inherit; color: inherit; }

/* ---------------- 版心 ---------------- */
.sheet {
  max-width: 1184px;
  margin: 0 auto;
  padding: 0 56px 64px;
}

.topline {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 20px;
  padding: 22px 0 14px;
  font-size: 11px;
  letter-spacing: .16em;
  color: var(--ink-3);
}
.topline .brand { color: var(--ink-2); letter-spacing: .2em; }
.topline .issue { color: var(--ink-3); }
.topline .today { letter-spacing: .12em; }

.mast { text-align: center; padding: 20px 0 16px; }
.mast h1 {
  font-family: var(--serif);
  font-size: 48px;
  font-weight: 400;
  letter-spacing: .2em;
  text-indent: .2em;
  line-height: 1.15;
}
.mast .deck {
  margin-top: 14px;
  font-size: 11.5px;
  letter-spacing: .18em;
  color: var(--ink-3);
}
.rule-2 { height: 2px; background: var(--rule-dark); }

/* ---------------- 版面索引 ---------------- */
.index {
  display: flex;
  align-items: center;
  gap: 26px;
  padding: 13px 0 12px;
  border-bottom: 1px solid var(--line);
  font-size: 11.5px;
  letter-spacing: .22em;
}
.idx-link {
  position: relative;
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  color: var(--ink-3);
  text-decoration: none;
  padding-bottom: 3px;
  transition: color .16s;
}
.idx-link:hover { color: var(--ink-2); }
.idx-link.router-link-active { color: var(--ink); }
.idx-link.router-link-active::after {
  content: "";
  position: absolute;
  left: 0; right: -.24em; bottom: 0;
  height: 1px;
  background: var(--ink);
}
.idx-badge {
  font-style: normal;
  font-size: 10px;
  letter-spacing: .04em;
  color: var(--neg);
  transform: translateY(-3px);
}
.idx-status {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--ink-3);
  letter-spacing: .12em;
  font-size: 10.5px;
}
.idx-status i { width: 4px; height: 4px; border-radius: 50%; background: var(--pos); }
.idx-status i.warn { background: var(--warn); }
.idx-status .gap { color: var(--line); }
.tnum { font-family: var(--num); letter-spacing: .04em; font-size: 11px; }

/* ---------------- 内容区 ---------------- */
.page { padding-top: 34px; }
/* 视图根节点是单个 div，用它来统一纵向节奏 */
.page > div > * + * { margin-top: 46px; }

.foot {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 20px;
  margin-top: 56px;
  padding-top: 14px;
  border-top: 1px solid var(--rule-dark);
  font-size: 10.5px;
  letter-spacing: .16em;
  color: var(--ink-3);
}

/* ---------------- 通用：不再有卡片 ---------------- */
.card {
  padding: 0;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}
.card h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 500;
  letter-spacing: .14em;
}
.card h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  letter-spacing: .1em;
}
.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding-bottom: 13px;
  border-bottom: 1px solid var(--rule-dark);
  margin-bottom: 2px;
}
.section-head p {
  margin: 7px 0 0;
  font-size: 11px;
  letter-spacing: .06em;
  color: var(--ink-3);
}
.stamp { font-size: 10.5px; letter-spacing: .14em; color: var(--ink-3); white-space: nowrap; }

.grid { display: grid; gap: 0; }
.grid-4 { grid-template-columns: repeat(4, 1fr); }
.grid-3 { grid-template-columns: repeat(3, 1fr); }
.grid-2 { grid-template-columns: repeat(2, 1fr); gap: 0; }

/* 数字条：靠留白和一条细线，不用底色 */
.grid-4 {
  border-bottom: 1px solid var(--line);
  padding-bottom: 26px;
}
.metric {
  display: flex;
  flex-direction: column;
  padding: 0 34px;
}
.metric:first-child { padding-left: 0; }
.metric:not(:first-child) { border-left: 1px solid var(--line); }
.metric .metric-label {
  font-size: 10.5px;
  letter-spacing: .2em;
  color: var(--ink-3);
  order: 1;
}
.metric strong {
  order: 2;
  margin-top: 15px;
  font-family: var(--num);
  font-size: 44px;
  font-weight: 400;
  letter-spacing: -.01em;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}
.metric .metric-sub {
  order: 3;
  margin-top: 11px;
  font-size: 11px;
  letter-spacing: .06em;
  color: var(--ink-3);
}

/* ---------------- 表格 ---------------- */
.table-wrap { overflow-x: auto; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  color: var(--ink-2);
}
th, td {
  padding: 13px 10px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: middle;
}
th {
  padding-top: 14px;
  color: var(--ink-3);
  font-weight: 500;
  font-size: 10.5px;
  letter-spacing: .18em;
  white-space: nowrap;
  border-bottom: 1px solid var(--line);
}
tbody tr:last-child td { border-bottom: 1px solid var(--line); }
tbody tr:hover { background: rgba(23, 22, 15, .028); }
tr.clickable { cursor: pointer; }
tr.clickable:focus { outline: 1px solid var(--ink); outline-offset: -1px; }

/* ---------------- 控件 ---------------- */
.btn {
  padding: 2px 0 4px;
  border: 0;
  border-bottom: 1px solid rgba(23, 22, 15, .45);
  border-radius: 0;
  color: var(--ink-2);
  background: transparent;
  cursor: pointer;
  font-size: 11.5px;
  letter-spacing: .16em;
  white-space: nowrap;
  transition: color .15s, border-color .15s;
}
.btn:hover:not(:disabled) { border-bottom-color: var(--ink); color: var(--ink); }
.btn.primary { border-bottom: 2px solid var(--ink); color: var(--ink); font-weight: 500; }
.btn.primary:hover:not(:disabled) { color: var(--ink); }
.btn.danger { border-bottom-color: rgba(166, 61, 47, .5); color: var(--neg); }
.btn.danger:hover:not(:disabled) { border-bottom-color: var(--neg); color: var(--neg); }
.btn.small {
  margin-right: 13px; padding: 0 0 2px;
  font-size: 10.5px; letter-spacing: .04em;
  border-bottom-color: var(--line);
}
.btn.small:last-child { margin-right: 0; }
.btn:disabled { opacity: .4; cursor: not-allowed; }

.form-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px 36px; padding-top: 22px; }
.field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: var(--ink-3);
  font-size: 10.5px;
  letter-spacing: .16em;
}
.field input, .field select, .toolbar select {
  width: 100%;
  padding: 7px 0 8px;
  border: 0;
  border-bottom: 1px solid rgba(23, 22, 15, .3);
  border-radius: 0;
  color: var(--ink);
  background: transparent;
  font-size: 14px;
  letter-spacing: 0;
  outline: none;
  transition: border-color .16s;
}
.field input:focus, .field select:focus, .toolbar select:focus {
  border-bottom-color: var(--ink);
}
.form-actions { display: flex; gap: 12px; margin-top: 26px; }
.toolbar { display: flex; align-items: center; gap: 14px; }
.toolbar select { width: auto; min-width: 110px; }

.error {
  padding: 10px 0 10px 14px;
  border-left: 2px solid var(--neg);
  color: var(--neg);
  font-size: 13px;
  line-height: 1.7;
}
.empty {
  padding: 30px 0;
  color: var(--ink-3);
  font-size: 12.5px;
  letter-spacing: .1em;
  text-align: center;
}
.muted { color: var(--ink-3); }

.status-tag {
  display: inline-block;
  padding: 0;
  border-radius: 0;
  background: none;
  color: var(--ink-3);
  font-size: 11px;
  letter-spacing: .14em;
  white-space: nowrap;
}
.status-tag.unread { color: var(--ink); font-weight: 500; }
.status-tag.read { color: var(--ink-3); }
.status-tag.handled { color: var(--ink-3); }

/* ---------------- 响应式 ---------------- */
@media (max-width: 1080px) {
  .grid-4 { grid-template-columns: repeat(2, 1fr); row-gap: 32px; }
  .grid-3 { grid-template-columns: 1fr; }
  .metric:nth-child(3) { padding-left: 0; border-left: 0; }
}
@media (max-width: 860px) {
  .sheet { padding: 0 22px 48px; }
  .mast h1 { font-size: 32px; letter-spacing: .14em; text-indent: .14em; }
  .topline { flex-wrap: wrap; gap: 8px 16px; }
  .index { flex-wrap: wrap; gap: 16px; }
  .idx-status { margin-left: 0; width: 100%; }
  .grid-4 { grid-template-columns: repeat(2, 1fr); row-gap: 28px; }
  .metric { padding: 0 20px; }
  .metric:nth-child(odd) { padding-left: 0; border-left: 0; }
  .metric:nth-child(even) { border-left: 1px solid var(--line); }
  .grid-2 { grid-template-columns: 1fr; }
  .grid-2 > * + * { margin-top: 32px; }
  .form-grid { grid-template-columns: 1fr; gap: 22px; }
}
@media (max-width: 620px) {
  .grid-4 { grid-template-columns: 1fr; }
  .metric { padding: 0; border-left: 0 !important; }
  .metric + .metric { margin-top: 22px; padding-top: 22px; border-top: 1px solid var(--line); }
}
</style>
