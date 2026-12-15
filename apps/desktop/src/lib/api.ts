import { API_URL } from './config'
import { useSession, type User } from './session'

/** Server error shape (develop.md §5): { code, message, ...extra }. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly extra: Record<string, unknown>

  constructor(status: number, code: string, message: string, extra: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.extra = extra
  }
}

export interface Tokens {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: User
}

async function toError(res: Response): Promise<ApiError> {
  let body: Record<string, unknown> = {}
  try {
    body = await res.json()
  } catch {
    // non-JSON error page
  }
  if (typeof body.code === 'string') {
    const { code, message, ...extra } = body
    return new ApiError(res.status, code, String(message ?? ''), extra)
  }
  // FastAPI validation errors come back as { detail: [...] }.
  if (res.status === 422) return new ApiError(422, 'VALIDATION', 'Invalid input', body)
  return new ApiError(res.status, 'HTTP_' + res.status, res.statusText)
}

async function send(path: string, init: RequestInit, token: string | null): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.body !== undefined) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  try {
    return await fetch(API_URL + path, { ...init, headers })
  } catch {
    throw new ApiError(0, 'OFFLINE', 'Network error')
  }
}

// One refresh at a time: parallel 401s wait for the same rotation instead of each
// spending the refresh token (a reused token revokes the whole login on the server).
let refreshing: Promise<boolean> | null = null

function refreshOnce(): Promise<boolean> {
  refreshing ??= (async () => {
    const { refreshToken, setSession, clear } = useSession.getState()
    if (!refreshToken) return false
    const res = await send(
      '/auth/refresh',
      { method: 'POST', body: JSON.stringify({ refresh_token: refreshToken }) },
      null,
    ).catch(() => null)
    if (res?.ok) {
      setSession(await res.json())
      return true
    }
    // Only a definite rejection logs out; a network blip keeps the session.
    if (res && res.status === 401) clear()
    return false
  })().finally(() => {
    refreshing = null
  })
  return refreshing
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  // After a restart only the refresh token is known: get an access token first
  // instead of spending a request on a certain 401.
  const { accessToken, refreshToken } = useSession.getState()
  if (!accessToken && refreshToken) await refreshOnce()
  let res = await send(path, init, useSession.getState().accessToken)
  if (res.status === 401 && useSession.getState().refreshToken && (await refreshOnce())) {
    res = await send(path, init, useSession.getState().accessToken)
  }
  if (!res.ok) throw await toError(res)
  return (res.status === 204 ? undefined : await res.json()) as T
}

export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
