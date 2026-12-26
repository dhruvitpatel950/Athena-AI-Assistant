export type User = { name: string }

const NOT_AVAILABLE = 'Athena is not available. Check that it is running.'

/** Return null if nobody is logged in. */
export async function getUser(): Promise<User | null> {
  const response = await fetch('/api/v1/auth/me')
  if (response.status === 401) return null
  if (!response.ok) throw new Error(NOT_AVAILABLE)
  return response.json()
}

export async function logIn(action: 'login' | 'register', fields: object): Promise<User> {
  const response = await fetch(`/api/v1/auth/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fields),
  }).catch(() => null)
  if (response?.ok) return response.json()
  if (response?.status === 422) throw new Error('Check what you entered. A username cannot contain @.')
  const { detail } = (await response?.json().catch(() => null)) ?? {}
  throw new Error(detail ?? NOT_AVAILABLE)
}

export async function logOut(): Promise<void> {
  const response = await fetch('/api/v1/auth/logout', { method: 'POST' })
  if (!response.ok) throw new Error(NOT_AVAILABLE)
}
