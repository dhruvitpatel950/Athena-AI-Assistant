import { type ChangeEvent, useEffect, useRef, useState } from 'react'
import Icon from '../../components/Icon'
import {
  deleteDocument,
  type Document,
  fileSize,
  listDocuments,
  uploadDocument,
} from '../../lib/documents'

const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' })

export default function Library() {
  const [documents, setDocuments] = useState<Document[] | null>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [uploading, setUploading] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  async function load() {
    try {
      setDocuments(await listDocuments())
    } catch (e) {
      setError((e as Error).message)
    }
  }
  useEffect(() => void load(), [])

  function retry() {
    setError('')
    load()
  }

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // so the same file can be chosen again
    if (!file) return
    setError('')
    setMessage(`Uploading ${file.name}`)
    setUploading(true)
    try {
      const isNew = await uploadDocument(file)
      setMessage(isNew ? `Saved ${file.name}` : `${file.name} is already in your library`)
    } catch (e) {
      setMessage('')
      setError((e as Error).message)
    }
    setUploading(false)
    load()
  }

  async function remove({ id, original_filename }: Document) {
    if (!confirm(`Delete "${original_filename}"? You cannot undo this.`)) return
    setError('')
    setMessage('')
    try {
      await deleteDocument(id)
    } catch (e) {
      setError((e as Error).message)
    }
    load()
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 md:px-8 md:py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-display text-3xl font-medium">Library</h1>
        <input
          ref={input}
          type="file"
          accept="application/pdf,.pdf"
          onChange={upload}
          aria-label="PDF file"
          className="hidden"
        />
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={uploading}
          className="button disabled:cursor-not-allowed disabled:text-muted"
        >
          <Icon name="plus" />
          Upload PDF
        </button>
      </div>
      <p className="mt-2 max-w-prose leading-6 text-soft">
        Your PDFs stay on this machine, up to 100 MB each. Athena cannot read them yet.
      </p>

      <p role="status" className="mt-6 min-h-6 text-sm wrap-anywhere text-soft">
        {message}
      </p>
      {error && (
        <div
          role="alert"
          className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-panel py-3 pr-3 pl-4"
        >
          <p>{error}</p>
          {!documents && (
            <button type="button" onClick={retry} className="button bg-surface">
              Try again
            </button>
          )}
        </div>
      )}

      {!documents ? (
        !error && <p className="text-soft">Loading</p>
      ) : documents.length === 0 ? (
        <p className="mt-2 text-soft">No documents yet</p>
      ) : (
        <ul className="mt-2">
          {documents.map((document) => (
            <li key={document.id} className="flex items-center gap-3 border-b border-line py-3 last:border-0">
              <div className="min-w-0 flex-1">
                <p className="wrap-anywhere">{document.original_filename}</p>
                <p className="mt-1 text-sm text-muted tabular-nums">
                  {fileSize(document.file_size)}, added {date.format(new Date(document.created_at))}
                </p>
              </div>
              <button
                type="button"
                onClick={() => remove(document)}
                aria-label={`Delete ${document.original_filename}`}
                title="Delete"
                className="flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-md text-muted transition-colors hover:text-ink"
              >
                <Icon name="delete" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}
