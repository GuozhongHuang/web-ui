import type { Settings, Task } from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.detail ?? `请求失败 (${response.status})`)
  }
  return response.json() as Promise<T>
}

export const api = {
  providers: () => request<Record<string, string[]>>('/api/meta/providers'),
  settings: () => request<Settings>('/api/settings'),
  saveSettings: (settings: Settings) => request<Settings>('/api/settings', { method: 'PUT', body: JSON.stringify(settings) }),
  tasks: () => request<Task[]>('/api/tasks'),
  task: (id: string) => request<Task>(`/api/tasks/${id}`),
  createTask: (task: string) => request<Task>('/api/tasks', { method: 'POST', body: JSON.stringify({ task }) }),
  action: (id: string, action: 'pause' | 'resume' | 'stop') => request<Task>(`/api/tasks/${id}/${action}`, { method: 'POST' }),
  answer: (id: string, response: string) => request<Task>(`/api/tasks/${id}/answer`, { method: 'POST', body: JSON.stringify({ response }) }),
}

