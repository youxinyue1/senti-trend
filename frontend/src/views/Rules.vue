<template>
  <div>
    <section class="card">
      <div class="section-head">
        <div><h2>{{ editingId ? `编辑规则 #${editingId}` : '新建预警规则' }}</h2><p>热度、负面占比、持续时长三个条件同时满足才触发</p></div>
      </div>
      <form @submit.prevent="submit">
        <div class="form-grid">
          <label class="field">绑定话题
            <select v-model="form.topicId" required>
              <option value="" disabled>请选择话题</option>
              <option v-for="topic in topics" :key="topic.topicId" :value="topic.topicId">{{ topic.name }}</option>
            </select>
          </label>
          <label class="field">热度阈值
            <input v-model="form.heatThreshold" type="number" min="0" step="0.1" required>
          </label>
          <label class="field">负面占比阈值（0—1）
            <input v-model="form.negRatioThreshold" type="number" min="0" max="1" step="0.01" required>
          </label>
          <label class="field">持续时长（分钟）
            <input v-model="form.durationMinutes" type="number" min="0" step="1" required>
          </label>
          <label class="field">通知渠道
            <input v-model="form.channel" required>
          </label>
          <label class="field checkbox-field">
            <span>规则状态</span>
            <span><input v-model="form.enabled" type="checkbox"> 启用</span>
          </label>
        </div>
        <div class="form-actions">
          <button class="btn primary" type="submit" :disabled="saving">{{ saving ? '保存中…' : editingId ? '保存修改' : '创建规则' }}</button>
          <button v-if="editingId" class="btn" type="button" @click="resetForm">取消编辑</button>
        </div>
      </form>
      <p v-if="error" class="error">{{ error }}</p>
    </section>

    <section class="card">
      <div class="section-head">
        <div><h2>规则列表</h2><p>每条规则只检查其绑定的一个话题</p></div>
        <button class="btn" :disabled="loading" @click="load">刷新</button>
      </div>
      <p v-if="loading" class="empty">加载中…</p>
      <div v-else-if="items.length" class="table-wrap">
        <table>
          <thead><tr><th>编号</th><th>绑定话题</th><th>热度 ≥</th><th>负面占比 ≥</th><th>持续时长</th><th>渠道</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="rule in items" :key="rule.ruleId">
              <td>#{{ rule.ruleId }}</td><td>{{ rule.topicName }}</td>
              <td>{{ rule.heatThreshold.toFixed(1) }}</td><td>{{ ratio(rule.negRatioThreshold) }}</td>
              <td>{{ rule.durationMinutes }} 分钟</td><td>{{ rule.channel }}</td>
              <td><span class="status-tag" :class="rule.enabled ? 'unread' : ''">{{ rule.enabled ? '已启用' : '已停用' }}</span></td>
              <td>
                <div class="row-actions">
                  <button class="btn small" @click="startEdit(rule)">编辑</button>
                  <button class="btn small" @click="toggle(rule)">{{ rule.enabled ? '停用' : '启用' }}</button>
                  <button class="btn small danger" @click="remove(rule)">删除</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">暂无规则，请先创建</p>
    </section>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { createRule, deleteRule, ranking, rules, toggleRule, updateRule } from '../api'

const items = ref([])
const topics = ref([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const editingId = ref(null)

const emptyForm = () => ({ topicId: '', heatThreshold: 80, negRatioThreshold: 0.6, durationMinutes: 30, channel: 'DASHBOARD', enabled: true })
const form = reactive(emptyForm())
const ratio = value => value == null ? '-' : `${(value * 100).toFixed(0)}%`

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [ruleData, topicData] = await Promise.all([rules(), ranking()])
    items.value = ruleData
    topics.value = topicData
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function payload() {
  return {
    topicId: Number(form.topicId),
    heatThreshold: Number(form.heatThreshold),
    negRatioThreshold: Number(form.negRatioThreshold),
    durationMinutes: Number(form.durationMinutes),
    channel: form.channel,
    enabled: form.enabled
  }
}

async function submit() {
  saving.value = true
  error.value = ''
  try {
    if (editingId.value) {
      await updateRule(editingId.value, payload())
    } else {
      await createRule(payload())
    }
    resetForm()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

function startEdit(rule) {
  editingId.value = rule.ruleId
  Object.assign(form, {
    topicId: rule.topicId,
    heatThreshold: rule.heatThreshold,
    negRatioThreshold: rule.negRatioThreshold,
    durationMinutes: rule.durationMinutes,
    channel: rule.channel,
    enabled: rule.enabled
  })
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function resetForm() {
  editingId.value = null
  Object.assign(form, emptyForm())
}

async function toggle(rule) {
  error.value = ''
  try {
    const updated = await toggleRule(rule.ruleId, !rule.enabled)
    const index = items.value.findIndex(item => item.ruleId === rule.ruleId)
    if (index >= 0) items.value[index] = updated
  } catch (e) {
    error.value = e.message
  }
}

async function remove(rule) {
  if (!window.confirm(`确定删除规则 #${rule.ruleId} 吗？`)) return
  error.value = ''
  try {
    await deleteRule(rule.ruleId)
    items.value = items.value.filter(item => item.ruleId !== rule.ruleId)
    if (editingId.value === rule.ruleId) resetForm()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<style scoped>
.checkbox-field > span:last-child { display: flex; align-items: center; gap: 6px; min-height: 38px; color: #1e293b; font-size: 13px; }
.checkbox-field input { width: auto; }
.row-actions { display: flex; gap: 6px; white-space: nowrap; }
</style>
