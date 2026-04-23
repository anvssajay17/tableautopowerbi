import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
})

api.interceptors.request.use((config) => {
  if (!(config.data instanceof FormData)) {
    config.headers['Content-Type'] = 'application/json'
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const detail = err.response?.data?.detail || err.message || 'Unknown error'
    throw new Error(detail)
  }
)

export async function uploadFile(file: File): Promise<{ job_id: string; status: string; filename: string }> {
  const form = new FormData()
  form.append('file', file)
  const res = await api.post('/migrate', form)
  return res.data
}

export async function getStatus(jobId: string) {
  const res = await api.get(`/status/${jobId}`)
  return res.data
}

export async function downloadPbix(jobId: string): Promise<Blob> {
  const res = await api.get(`/download/${jobId}`, { responseType: 'blob' })
  return res.data
}

export async function submitFeedback(payload: {
  reproducibility_id: string
  action: 'approve' | 'reject' | 'edit'
  corrected_dax?: string
  user_note?: string
}) {
  const res = await api.post('/feedback', payload)
  return res.data
}

export async function getReport(jobId: string) {
  const res = await api.get(`/report/${jobId}`)
  return res.data
}

export async function getReviewItems(jobId: string) {
  const res = await api.get(`/review-items/${jobId}`)
  return res.data
}

export default api
