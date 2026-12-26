import { api } from './api.ts'

export type Document = {
  id: number
  original_filename: string
  file_size: number
  created_at: string
  status: 'uploaded' | 'processing' | 'ready' | 'failed'
  error_message: string | null
  page_count: number | null
  structure_source: 'outline' | 'headings' | null
  sections: { title: string; page_start: number; page_end: number }[]
}

const MAX_BYTES = 100 * 1024 * 1024
const NOT_AVAILABLE = 'Athena is not available. Check that it is running.'

async function request(path = '', options?: RequestInit): Promise<Response> {
  const response = await api(`/api/v1/documents${path}`, options).catch(() => null)
  if (!response) throw new Error(NOT_AVAILABLE)
  if (response.ok) return response
  const { detail } = await response.json().catch(() => ({}))
  throw new Error(typeof detail === 'string' ? detail : NOT_AVAILABLE)
}

export const listDocuments = async (): Promise<Document[]> => (await request()).json()

/** Return false if the same file is already in the library. */
export async function uploadDocument(file: File): Promise<boolean> {
  // Check here too: a server that refuses a large file can look like a lost connection.
  if (file.size > MAX_BYTES) throw new Error('This file is larger than 100 MB.')
  const body = new FormData()
  body.append('file', file)
  return (await request('', { method: 'POST', body })).status === 201
}

export const deleteDocument = (id: number) => request(`/${id}`, { method: 'DELETE' })

export const retryDocument = (id: number) => request(`/${id}/retry`, { method: 'POST' })

export const isWaiting = ({ status }: Document) => status === 'uploaded' || status === 'processing'

export const fileSize = (bytes: number) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`
