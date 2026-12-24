const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(API + path, {
    signal: AbortSignal.timeout(30000),
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  })
  const payload = await response.json()
  if (!response.ok) {
    const detail = payload?.detail
    throw new Error(detail?.message || detail?.[0]?.msg || 'Request failed')
  }
  return payload as T
}
