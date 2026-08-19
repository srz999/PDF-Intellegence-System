import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
})

const TOKEN_KEY = 'pdfintel_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

apiClient.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// The backend issues short-lived JWTs (see JWT_EXPIRE_MINUTES) so a logged-in
// session naturally expires. When that happens, any authenticated request
// starts coming back 401. Rather than let that surface as a confusing
// per-page error, clear the stale token here and broadcast an event that
// AuthContext listens for to drop the user back to the login screen.
// Guest requests (share-link viewers, using X-Share-Token instead of a JWT)
// never carry a token in the first place, so this never affects them.
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error?.response?.status === 401 && getToken()) {
      setToken(null)
      window.dispatchEvent(new Event('pdfintel:session-expired'))
    }
    return Promise.reject(error)
  },
)

// A random, per-browser id used to identify an anonymous guest's chat
// conversation on a shared PDF (no account needed). Persisted so refreshing
// the page keeps the same conversation thread.
const GUEST_ID_KEY = 'pdfintel_guest_id'

export function getGuestId(): string {
  let id = localStorage.getItem(GUEST_ID_KEY)
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem(GUEST_ID_KEY, id)
  }
  return id
}

const GUEST_NAME_KEY = 'pdfintel_guest_name'

export function getGuestName(): string | null {
  return localStorage.getItem(GUEST_NAME_KEY)
}

export function setGuestName(name: string) {
  localStorage.setItem(GUEST_NAME_KEY, name)
}
