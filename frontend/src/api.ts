export interface CurrentUser {
  id?: number | string
  username?: string
  email?: string
  role?: string
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })

  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || data.message || `Request failed (${res.status})`)
  }
  return data as T
}

export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  const res = await fetch('/api/v1/auth/me', {
    credentials: 'include',
  })
  if (!res.ok) {
    return null
  }
  return (await res.json()) as CurrentUser
}
