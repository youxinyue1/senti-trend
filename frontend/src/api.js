const BASE_URL = '/api'

async function request(path, options = {}) {
  const { headers = {}, ...rest } = options
  const response = await fetch(`${BASE_URL}${path}`, {
    ...rest,
    headers: { 'Content-Type': 'application/json', ...headers }
  })
  const text = await response.text()
  let data = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = text
    }
  }
  if (!response.ok) {
    const error = new Error(data?.error || `请求失败（${response.status}）`)
    error.status = response.status
    throw error
  }
  return data
}

const withBody = (method, data) => ({ method, body: JSON.stringify(data) })

export const health = () => request('/health')
export const summary = () => request('/dashboard/summary')
export const ranking = () => request('/dashboard/ranking')
export const pipeline = () => request('/dashboard/pipeline')
export const evaluation = () => request('/dashboard/evaluation')
export const topicDetail = id => request(`/topics/${id}`)

export const searchPosts = params => {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value != null) query.set(key, value)
  })
  return request(`/posts?${query.toString()}`)
}
export const analyzeText = text => request('/analyze', withBody('POST', { text }))

export const sources = () => request('/collect/sources')
export const collectTasks = () => request('/collect/tasks')
export const triggerCollect = (sourceId, keyword) => {
  const query = new URLSearchParams({ sourceId })
  if (keyword) query.set('keyword', keyword)
  return request(`/collect/trigger?${query.toString()}`, { method: 'POST' })
}
export const refreshAnalysis = () => request('/collect/refresh', { method: 'POST' })

export const alerts = status => request(`/alerts${status ? `?status=${encodeURIComponent(status)}` : ''}`)
export const unreadCount = () => request('/alerts/unread-count')
export const evaluate = () => request('/alerts/evaluate', { method: 'POST' })
export const lastRun = () => request('/alerts/last-run')
export const readAlert = id => request(`/alerts/${id}/read`, { method: 'POST' })
export const readAll = () => request('/alerts/read-all', { method: 'POST' })

export const rules = () => request('/rules')
export const createRule = data => request('/rules', withBody('POST', data))
export const updateRule = (id, data) => request(`/rules/${id}`, withBody('PUT', data))
export const toggleRule = (id, enabled) => request(`/rules/${id}/enabled`, withBody('PATCH', { enabled }))
export const deleteRule = id => request(`/rules/${id}`, { method: 'DELETE' })
