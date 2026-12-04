import axios from 'axios'
import toast from 'react-hot-toast'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const WORKSPACE_TOKEN_KEY = 'resumeiq-workspace-token'
const WORKSPACE_TOKEN_PATTERN = /^[A-Za-z0-9_-]{32,128}$/

export const apiClient = axios.create({
  baseURL: BASE_URL,
  timeout: 120_000, // 2 min — LLM calls can be slow
})

export function getWorkspaceToken(): string {
  let token = localStorage.getItem(WORKSPACE_TOKEN_KEY)
  if (!token) {
    token = crypto.randomUUID()
    localStorage.setItem(WORKSPACE_TOKEN_KEY, token)
  }
  return token
}

export function setWorkspaceToken(token: string): void {
  const normalized = token.trim()
  if (!WORKSPACE_TOKEN_PATTERN.test(normalized)) {
    throw new Error('Enter a valid workspace recovery key.')
  }
  localStorage.setItem(WORKSPACE_TOKEN_KEY, normalized)
}

apiClient.interceptors.request.use((config) => {
  config.headers.set('X-Workspace-Token', getWorkspaceToken())
  return config
})

// Global error handler
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.message ||
      'Something went wrong'
    toast.error(message)
    return Promise.reject(error)
  },
)
