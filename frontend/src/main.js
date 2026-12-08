import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Overview from './views/Overview.vue'
import Leaderboard from './views/Leaderboard.vue'
import Compare from './views/Compare.vue'
import Posts from './views/Posts.vue'
import SentimentLab from './views/SentimentLab.vue'
import Collect from './views/Collect.vue'
import TopicDetail from './views/TopicDetail.vue'
import Alerts from './views/Alerts.vue'
import Rules from './views/Rules.vue'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview,
      meta: { title: '系统总览', group: 'OVERVIEW', desc: '采集 · 清洗 · 去重 · 聚类 · 情感判定，全链路真实处理量' } },
    { path: '/ranking', name: 'ranking', component: Leaderboard,
      meta: { title: '热点话题榜单', group: 'RANKING', desc: '按当前热度降序排列的活跃话题，点击任意一行查看详情' } },
    { path: '/compare', name: 'compare', component: Compare,
      meta: { title: '话题对比', group: 'COMPARE', desc: '最多四个话题同屏对照：走势、热度、情感构成与峰值时段' } },
    { path: '/posts', name: 'posts', component: Posts,
      meta: { title: '帖子检索', group: 'ARCHIVE', desc: '按关键词、话题、平台与极性组合检索，逐条核对判定依据' } },
    { path: '/lab', name: 'lab', component: SentimentLab,
      meta: { title: '情感实验室', group: 'ANALYSIS', desc: '任意输入一段文本，现场查看清洗、分词与级联判定的中间结果' } },
    { path: '/collect', name: 'collect', component: Collect,
      meta: { title: '采集任务', group: 'PIPELINE', desc: '数据源、任务状态与重试记录，可手动触发采集或重算分析' } },
    { path: '/topics/:id', name: 'topic-detail', component: TopicDetail,
      meta: { title: '话题详情', group: 'TOPIC', desc: '单话题的发帖走势、情感构成与逐条判定明细' } },
    { path: '/alerts', name: 'alerts', component: Alerts,
      meta: { title: '预警中心', group: 'ALERTING', desc: '热度、负面占比与持续时长三条件同时满足才触发' } },
    { path: '/rules', name: 'rules', component: Rules,
      meta: { title: '预警规则', group: 'ALERTING', desc: '每条规则只检查其绑定的一个话题，整点自动巡检' } }
  ]
})

createApp(App).use(router).mount('#app')
