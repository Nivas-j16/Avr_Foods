import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { useAuthStore } from '../store/auth'

// Development: /api is proxied to Django by Vite. Production: VITE_API_URL points at the API server
// (e.g. https://avr-foods-api.onrender.com), so requests go straight there and rate limits see real client IPs.
const API_ROOT = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')
export const API_BASE = `${API_ROOT}/api`

export const api = axios.create({ baseURL: API_BASE })

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean }
let refreshing: Promise<string | null> | null = null

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken, setTokens, logout } = useAuthStore.getState()
  if (!refreshToken) return null
  try {
    const { data } = await axios.post(`${API_BASE}/auth/refresh/`, { refresh: refreshToken })
    setTokens(data.access, data.refresh ?? refreshToken)
    return data.access as string
  } catch {
    logout()
    return null
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as RetryConfig | undefined
    if (error.response?.status === 401 && original && !original._retry) {
      original._retry = true
      refreshing ??= refreshAccessToken().finally(() => {
        refreshing = null
      })
      const token = await refreshing
      if (token) {
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      }
    }
    return Promise.reject(error)
  },
)

/** Turns a DRF error response into a readable message. */
export function apiErrorMessage(error: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (!axios.isAxiosError(error)) return fallback
  const data = error.response?.data
  if (!data) return error.message || fallback
  if (typeof data.detail === 'string') return data.detail
  if (typeof data === 'object') {
    const [field, messages] = Object.entries(data)[0] ?? []
    const first = Array.isArray(messages) ? messages[0] : messages
    if (typeof first === 'string') return field && field !== 'non_field_errors' ? `${field}: ${first}` : first
  }
  return fallback
}
