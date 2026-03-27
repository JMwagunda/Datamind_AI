import axios, { AxiosInstance, AxiosError } from 'axios'
import type { TokenResponse, User, Dataset, AnalysisJob, Report, ReportDownload, AuditLog, HealthResponse } from '../types'

const BASE_URL = (import.meta as any).env?.VITE_API_URL || '/api'

const api: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
})

let _accessToken: string | null = localStorage.getItem('access_token')
let _refreshToken: string | null = localStorage.getItem('refresh_token')

export const tokenStore = {
  set(access: string, refresh: string) {
    _accessToken = access; _refreshToken = refresh
    localStorage.setItem('access_token', access)
    localStorage.setItem('refresh_token', refresh)
  },
  clear() {
    _accessToken = null; _refreshToken = null
    localStorage.removeItem('access_token'); localStorage.removeItem('refresh_token')
  },
  getAccess: () => _accessToken,
  getRefresh: () => _refreshToken,
}

api.interceptors.request.use((config) => {
  if (_accessToken) config.headers.Authorization = `Bearer ${_accessToken}`
  return config
})

let isRefreshing = false
let failedQueue: Array<{ resolve: (v: string) => void; reject: (e: unknown) => void }> = []

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as typeof error.config & { _retry?: boolean }
    if (error.response?.status === 401 && !original?._retry && _refreshToken) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => { failedQueue.push({ resolve, reject }) })
          .then((token) => { if (original) original.headers!.Authorization = `Bearer ${token}`; return api(original!) })
      }
      original!._retry = true; isRefreshing = true
      try {
        const { data } = await axios.post<TokenResponse>(`${BASE_URL}/auth/refresh`, { refresh_token: _refreshToken })
        tokenStore.set(data.access_token, data.refresh_token)
        failedQueue.forEach((p) => p.resolve(data.access_token)); failedQueue = []
        original!.headers!.Authorization = `Bearer ${data.access_token}`
        return api(original!)
      } catch {
        failedQueue.forEach((p) => p.reject(error)); failedQueue = []
        tokenStore.clear(); window.location.href = '/login'
      } finally { isRefreshing = false }
    }
    return Promise.reject(error)
  }
)

export const authApi = {
  login: (email: string, password: string) => api.post<TokenResponse>('/auth/login', { email, password }).then((r) => r.data),
  register: (email: string, full_name: string, password: string) => api.post<User>('/auth/register', { email, full_name, password }).then((r) => r.data),
  me: () => api.get<User>('/auth/me').then((r) => r.data),
  logout: () => api.post('/auth/logout').then(() => tokenStore.clear()),
}

export const datasetsApi = {
  list: (skip = 0, limit = 20) => api.get<{ datasets: Dataset[]; total: number }>('/datasets', { params: { skip, limit } }).then((r) => r.data),
  get: (id: string) => api.get<Dataset>(`/datasets/${id}`).then((r) => r.data),
  upload: (file: File, name: string, onProgress?: (pct: number) => void) => {
    const form = new FormData(); form.append('file', file); form.append('name', name)
    return api.post<Dataset>('/datasets/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => { if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100)) },
    }).then((r) => r.data)
  },
  delete: (id: string) => api.delete(`/datasets/${id}`),
}

export const analysisApi = {
  run: (dataset_id: string, problem_statement: string) => api.post<AnalysisJob>('/analysis/run', { dataset_id, problem_statement }).then((r) => r.data),
  status: (job_id: string) => api.get<AnalysisJob>(`/analysis/${job_id}/status`).then((r) => r.data),
  followup: (job_id: string, question: string) => api.post<{ answer: string }>(`/analysis/${job_id}/followup`, { question }).then((r) => r.data),
  wsUrl: (job_id: string) => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${proto}//${window.location.host}/api/analysis/ws/${job_id}?token=${tokenStore.getAccess()}`
  },
}

export const reportsApi = {
  list: (skip = 0, limit = 20) => api.get<Report[]>('/reports', { params: { skip, limit } }).then((r) => r.data),
  get: (id: string) => api.get<Report>(`/reports/${id}`).then((r) => r.data),
  download: (id: string) => api.get<ReportDownload>(`/reports/${id}/download`).then((r) => r.data),
  toggleShare: (id: string) => api.patch<{ is_shared: boolean }>(`/reports/${id}/share`).then((r) => r.data),
}

export const adminApi = {
  health: () => api.get<HealthResponse>('/admin/health').then((r) => r.data),
  users: () => api.get<{ users: User[]; total: number }>('/admin/users').then((r) => r.data),
  createUser: (data: { email: string; full_name: string; password: string; role: string }) => api.post<User>('/admin/users', data).then((r) => r.data),
  deactivateUser: (id: string) => api.patch(`/admin/users/${id}/deactivate`),
  auditLogs: (skip = 0, limit = 100) => api.get<AuditLog[]>('/admin/audit-logs', { params: { skip, limit } }).then((r) => r.data),
}

export default api
