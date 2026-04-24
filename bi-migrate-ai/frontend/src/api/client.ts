import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
})

api.interceptors.request.use((config) => {
  if (!(config.data instanceof FormData)) {
    config.headers['Content-Type'] = 'application/json'
  } else {
    // Let the browser set multipart/form-data with the correct boundary automatically
    delete config.headers['Content-Type']
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const data = err.response?.data
    let detail = err.message || 'Unknown error'
    if (data) {
      if (typeof data === 'string') detail = data
      else if (data.detail) {
        detail = Array.isArray(data.detail)
          ? data.detail.map((d: any) => `${d.loc?.join('.')}: ${d.msg}`).join('; ')
          : String(data.detail)
      } else {
        try { detail = JSON.stringify(data) } catch { /* ignore */ }
      }
    }
    throw new Error(detail)
  }
)

export async function uploadFile(file: File): Promise<{ job_id: string; status: string; filename: string }> {
  const form = new FormData()
  form.append('file', file)
  // Use fetch directly so the browser sets Content-Type: multipart/form-data
  // with the correct boundary automatically. Axios interceptors override it.
  const res = await fetch('/api/migrate', { method: 'POST', body: form })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const data = await res.json()
      if (data.detail) {
        detail = Array.isArray(data.detail)
          ? data.detail.map((d: any) => `${d.loc?.join('.')}: ${d.msg}`).join('; ')
          : String(data.detail)
      }
    } catch { /* ignore parse error */ }
    throw new Error(detail)
  }
  return res.json()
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
