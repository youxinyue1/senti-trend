<template>
  <div>
    <section class="grid grid-2">
      <div class="card">
        <div class="section-head">
          <div><h3>输入一段文本</h3><p>与线上同一条链路：先清洗，再分词，最后级联判定</p></div>
        </div>
        <textarea v-model="text" class="editor" rows="7" maxlength="2000"
                  placeholder="输入任意一条帖子、评论或标题，例如：食堂又涨价了，学生意见很大"></textarea>
        <div class="editor-foot">
          <button class="btn primary" :disabled="loading || !text.trim()" @click="run">
            {{ loading ? '判定中…' : '开始判定' }}
          </button>
          <span class="muted tnum">{{ text.length }} / 2000</span>
          <span class="muted">回车换行不判定，点左侧按钮提交</span>
        </div>
        <div class="samples">
          <span class="muted">试试：</span>
          <button v-for="sample in samples" :key="sample" class="btn small" @click="useSample(sample)">
            {{ sample }}
          </button>
        </div>
        <ul class="notes">
          <li><b>规则通道</b>命中 ≥ 2 个情感词且置信 ≥ 0.4，直接出结论，不调模型</li>
          <li><b>模型兜底</b>证据不足时转大模型，逐条记录判定理由</li>
          <li><b>离线口径</b>macro F1 0.625，中文反讽仍是主要失分点</li>
        </ul>
      </div>

      <div class="card">
        <div class="section-head">
          <div><h3>判定结果</h3><p>展示中间产物，便于核对模型到底看懂了什么</p></div>
          <span v-if="result" class="stamp">{{ result.algoAvailable ? '算法服务在线' : '算法服务离线' }}</span>
        </div>

        <p v-if="error" class="error">{{ error }}</p>
        <template v-else-if="result && result.sentiment">
          <div class="verdict">
            <span class="verdict-label" :class="result.sentiment.label?.toLowerCase()">
              {{ labelText(result.sentiment.label) }}
            </span>
            <div class="verdict-meta">
              <div><strong class="tnum">{{ scoreText(result.sentiment.score) }}</strong><span>情感得分 −1 ~ +1</span></div>
              <div><strong>{{ pathText }}</strong><span>判定路径</span></div>
              <div><strong>{{ confidenceText(result.sentiment.confidence) }}</strong><span>置信度</span></div>
            </div>
          </div>

          <!-- 得分尺：一根 −1…+1 的轴，指针停在实际得分上 -->
          <div class="score-axis">
            <span class="sa-line"></span>
            <span v-for="p in [0, 25, 50, 75, 100]" :key="p" class="sa-tick"
                  :class="{ mid: p === 50 }" :style="{ left: `${p}%` }"></span>
            <em class="sa-end neg">−1</em>
            <em class="sa-end pos">+1</em>
            <i class="sa-pointer" :style="{ left: `${pointerPct}%` }"></i>
          </div>

          <!-- 判定走过的四步，一步一步点亮，步与步之间连一道箭头 -->
          <div class="steps">
            <template v-for="(step, i) in steps" :key="step">
              <span class="step" :style="{ animationDelay: `${i * .18}s` }">
                <b>{{ i + 1 }}</b>{{ step }}
              </span>
              <span v-if="i < steps.length - 1" class="flow-arrow" :style="{ animationDelay: `${i * .18 + .1}s` }">→</span>
            </template>
          </div>

          <dl class="facts">
            <div><dt>清洗后文本</dt><dd>{{ result.normalized || '（清洗后为空）' }}</dd></div>
            <div>
              <dt>分词结果</dt>
              <dd class="tokens"><span v-for="(token, i) in result.tokens" :key="i">{{ token }}</span></dd>
            </div>
            <div>
              <dt>命中情感词</dt>
              <dd>
                <template v-if="result.sentiment.ruleHits?.length">
                  <span v-for="word in result.sentiment.ruleHits" :key="word" class="hit">{{ word }}</span>
                </template>
                <span v-else class="muted">未命中，需要语义通道兜底</span>
              </dd>
            </div>
            <div><dt>是否需转大模型</dt><dd>{{ result.sentiment.needLlm ? '是（规则证据不足）' : '否（规则证据充分）' }}</dd></div>
            <div v-if="result.sentiment.reason"><dt>判定理由</dt><dd>{{ result.sentiment.reason }}</dd></div>
          </dl>
        </template>
        <p v-else-if="result && result.error" class="error">{{ result.error }}</p>
        <p v-else class="empty">输入文本后点击“开始判定”</p>
      </div>
    </section>

    <section v-if="history.length" class="card">
      <div class="section-head">
        <div><h3>本次会话的判定记录</h3><p>只保存在浏览器内，刷新后清空，不写入数据库</p></div>
        <button class="btn" @click="history = []">清 空</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>文本</th><th>极性</th><th class="num">得分</th><th>路径</th><th>置信度</th></tr></thead>
          <tbody>
            <tr v-for="(item, index) in history" :key="index">
              <td class="history-text">{{ item.text }}</td>
              <td><span :class="item.label?.toLowerCase()">{{ labelText(item.label) }}</span></td>
              <td class="num tnum">{{ scoreText(item.score) }}</td>
              <td>{{ item.method }}</td>
              <td>{{ confidenceText(item.confidence) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { analyzeText } from '../api'

const text = ref('')
const result = ref(null)
const history = ref([])
const loading = ref(false)
const error = ref('')

const samples = [
  '食堂又涨价了，学生非常不满',
  '这家店的环境不错，就是上菜太慢了',
  '今天天气不错，适合出去走走'
]

const labelText = value => ({ POS: '正向', NEU: '中性', NEG: '负向' }[value] || '未判定')
const scoreText = value => value == null ? '—' : Number(value).toFixed(2)
const confidenceText = value => ({ HIGH: '高', LOW: '低' }[value] || '—')

const pathText = computed(() => {
  const s = result.value?.sentiment
  if (!s) return '—'
  if (s.method === 'LLM') return '大模型'
  return s.confidence === 'LOW' ? '规则降级' : '规则直判'
})

const steps = computed(() => {
  const s = result.value?.sentiment
  if (!s) return []
  return ['清洗文本', '分词', '规则命中', s.needLlm ? '转大模型复核' : '规则直出']
})

const pointerPct = computed(() => {
  const score = Number(result.value?.sentiment?.score ?? 0)
  return Math.min(100, Math.max(0, ((score + 1) / 2) * 100))
})

function useSample(sample) {
  text.value = sample
  run()
}

async function run() {
  if (!text.value.trim()) return
  loading.value = true
  error.value = ''
  try {
    result.value = await analyzeText(text.value)
    if (result.value.sentiment) {
      history.value.unshift({
        text: text.value.length > 60 ? `${text.value.slice(0, 60)}…` : text.value,
        ...result.value.sentiment
      })
      history.value = history.value.slice(0, 6)
    }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 左栏与右栏等高，注记被推到卡片底部，底部与右栏齐平 */
.grid-2 { align-items: stretch; }
.grid-2 > .card:first-child { display: flex; flex-direction: column; }
.editor {
  box-sizing: border-box; flex: 0 0 auto; height: 76px; width: 100%; max-width: 300px;
  margin-top: 18px; padding: 12px 16px 10px;
  border: 1px solid var(--line-soft);
  background: rgba(255, 255, 255, .2);
  color: var(--ink);
  font-family: var(--serif); font-size: 15px; line-height: 1.95;
  resize: none; outline: none;
  transition: border-color .25s ease, background-color .25s ease;
}
.editor::placeholder { color: var(--ink-3); font-family: var(--sans); font-size: 13px; }
.editor:focus { border-color: var(--ink-3); background: rgba(255, 255, 255, .62); }
.editor-foot { display: flex; align-items: center; gap: 14px; margin-top: 22px; font-size: 10.5px; }
.editor-foot .btn { flex: 0 0 auto; }
.samples { display: flex; flex-direction: column; align-items: flex-start; gap: 7px; margin-top: 16px; font-size: 10.5px; }
.samples .btn.small { max-width: 100%; text-align: left; white-space: normal; line-height: 1.6; }

/* 左栏底部的三点注记，把空出来的位置填成一条“编务说明” */
.notes {
  margin: auto 0 0; padding: 14px 0 0; list-style: none;
  border-top: 1px solid var(--line-soft);
}
.notes li {
  display: grid; grid-template-columns: 68px 1fr; gap: 14px;
  padding: 9px 0; font-size: 11.5px; line-height: 1.85; color: var(--ink-3);
  border-bottom: 1px solid var(--line-soft);
}
.notes li b { font-weight: 500; color: var(--ink-2); letter-spacing: .08em; }

.verdict { display: flex; align-items: center; gap: 26px; padding: 22px 0 20px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.verdict-label { font-family: var(--serif); font-size: 40px; letter-spacing: .12em; line-height: 1; }
.verdict-label.pos { color: var(--pos); }
.verdict-label.neg { color: var(--neg); }
.verdict-label.neu { color: var(--ink-3); }
.verdict-meta { display: flex; gap: 26px; }
.verdict-meta div { display: flex; flex-direction: column; gap: 6px; }
.verdict-meta strong { font-size: 17px; font-weight: 500; }
.verdict-meta span { font-size: 10.5px; letter-spacing: .12em; color: var(--ink-3); }

/* 得分尺 */
.score-axis { position: relative; height: 52px; margin-top: 18px; }
.sa-line { position: absolute; left: 0; right: 0; top: 24px; height: 1px; background: var(--line); }
.sa-tick { position: absolute; top: 24px; width: 1px; height: 5px; background: var(--line); }
.sa-tick.mid { top: 18px; height: 12px; background: rgba(23, 22, 15, .35); }
.sa-end {
  position: absolute; top: 14px; font-family: var(--num); font-style: normal;
  font-size: 10.5px; color: var(--ink-3);
}
.sa-end.neg { left: 0; }
.sa-end.pos { right: 0; }
.sa-pointer {
  position: absolute; top: 15px; width: 2px; height: 21px;
  background: var(--neg);
  transition: left 1.05s cubic-bezier(.2, .8, .2, 1);
}
.sa-pointer::after {
  content: ""; position: absolute; left: 50%; bottom: -6px;
  width: 5px; height: 5px; margin-left: -2.5px; border-radius: 50%; background: var(--neg);
}

/* 四步判定 */
.steps { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 10px; padding: 16px 0 22px; border-bottom: 1px solid var(--line); }
.flow-arrow {
  font-family: var(--num); font-size: 12px; color: var(--line);
}
.step {
  position: relative;
  padding: 0 2px 8px;
  color: var(--ink-3);
  font-size: 12.5px;
  letter-spacing: .06em;
}
.step b {
  display: inline-block; width: 17px; height: 17px; margin-right: 7px;
  border: 1px solid var(--line); border-radius: 50%;
  font-family: var(--num); font-weight: 400; font-size: 9.5px;
  line-height: 15px; text-align: center; color: var(--ink-3);
  animation-delay: inherit;
}
@keyframes step-no {
  from { border-color: var(--line); color: var(--line); }
  to { border-color: rgba(166, 61, 47, .55); color: var(--neg); }
}
.step::after {
  content: "";
  position: absolute; left: 0; bottom: 0;
  height: 1px; width: 0;
  background: var(--ink);
  animation-delay: inherit;
}
@keyframes step-on {
  from { opacity: .25; color: var(--line); }
  to { opacity: 1; color: var(--ink); }
}
@keyframes step-rule { to { width: 100%; } }

.facts { margin: 0; padding-top: 6px; }
.facts > div { display: grid; grid-template-columns: 96px 1fr; gap: 16px; padding: 12px 0; border-bottom: 1px solid var(--line-soft); }
.facts dt { color: var(--ink-3); font-size: 10px; letter-spacing: .16em; }
.facts dd { margin: 0; font-size: 12.5px; line-height: 1.8; color: var(--ink-2); }
.tokens { display: flex; flex-wrap: wrap; gap: 5px 10px; }
.tokens span { border-bottom: 1px solid var(--line); }
.hit { display: inline-block; margin-right: 10px; color: var(--neg); border-bottom: 1px solid var(--line); }
.history-text { max-width: 420px; line-height: 1.7; }
.num { text-align: right; }
.pos { color: var(--pos); }
.neg { color: var(--neg); }
.neu { color: var(--ink-3); }
@media (max-width: 860px) { .verdict-meta { gap: 18px; } }
</style>
