const BASE = '/api/v1'
async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: {'Content-Type': 'application/json', ...(options.headers || {})},
    ...options
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join('；') : data.detail
    throw new Error(detail || `HTTP ${response.status}`)
  }
  return data
}
export const api = {
  health: () => request('/health'),
  getProfile: () => request('/profile'),
  saveProfile: (data) => request('/profile', {method: 'PUT', body: JSON.stringify(data)}),
  search: (data) => request('/papers/search', {method: 'POST', body: JSON.stringify(data)}),
  importCnki: (data) => request('/papers/import/cnki', {method: 'POST', body: JSON.stringify(data)}),
  getPapers: () => request('/papers'),
  getPaper: (id, signal) => request(`/papers/${id}`, {signal}),
  recommendations: (signal) => request('/papers/recommendations', {signal}),
  getFavorites: () => request('/favorites'),
  addFavorite: (id) => request(`/favorites/${id}`, {method: 'POST'}),
  updateFavorite: (id, data) => request(`/favorites/${id}`, {method: 'PUT', body: JSON.stringify(data)}),
  removeFavorite: (id) => request(`/favorites/${id}`, {method: 'DELETE'}),
  aiStatus: () => request('/ai/status'),
  getAnalysis: (id, signal) => request(`/ai/papers/${id}`, {signal}),
  analyze: (id, signal) => request(`/ai/papers/${id}`, {method: 'POST', signal}),
  compare: (ids) => request('/ai/compare', {method: 'POST', body: JSON.stringify({paper_ids: ids})}),
  testAI: () => request('/ai/test', {method: 'POST'})
}
