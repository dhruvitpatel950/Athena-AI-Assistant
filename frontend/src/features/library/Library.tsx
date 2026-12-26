import { type ChangeEvent, useEffect, useRef, useState } from 'react'
import Icon from '../../components/Icon'
import {
  deleteDocument,
  type Document,
  fileSize,
  isWaiting,
  listDocuments,
  retryDocument,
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

  // Look again until all PDFs are read. Each answer is a new list, so this starts the next wait.
  useEffect(() => {
    if (!documents?.some(isWaiting)) return
    const timer = setTimeout(async () => {
      const latest = await listDocuments().catch(() => null)
      setDocuments((shown) => latest ?? (shown && [...shown]))
    }, 2000)
    return () => clearTimeout(timer)
  }, [documents])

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

  async function readAgain(id: number) {
    setError('')
    setMessage('')
    try {
      await retryDocument(id)
    } catch (e) {
      setError((e as Error).message)
    }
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
    <main className="mx-auto max-w-[800px] px-4 py-6 md:px-8 md:py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="title">Library</h1>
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
      <p className="mt-1.5 max-w-prose text-sm leading-5 text-soft">
        Up to 100 MB each. The files stay on this machine, but Athena sends their text to OpenAI to make it searchable. Then ask about them in the chat.
      </p>

      <p role="status" className="mt-3 min-h-5 text-[13px] leading-5 wrap-anywhere text-soft">
        {message}
      </p>
      {error && (
        <div
          role="alert"
          className="notice mt-2"
        >
          <p>{error}</p>
          {!documents && (
            <button type="button" onClick={retry} className="button">
              Try again
            </button>
          )}
        </div>
      )}

      {!documents ? (
        !error && <p className="text-sm text-soft">Loading</p>
      ) : documents.length === 0 ? (
        <p className="group-box mt-2 px-4 py-10 text-center text-sm text-muted">No documents yet</p>
      ) : (
        <ul className="group-box mt-2 divide-y divide-line">
          {documents.map((document) => (
            <li key={document.id} className="flex items-start gap-3 py-3 pr-2 pl-4">
              <span className="pt-0.5 text-muted">
                <Icon name="file" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm leading-5 font-medium wrap-anywhere">{document.original_filename}</p>
                <p className="mt-0.5 text-[13px] leading-5 text-muted tabular-nums">
                  {document.page_count && `${document.page_count} ${document.page_count === 1 ? 'page' : 'pages'}, `}
                  {fileSize(document.file_size)}, added {date.format(new Date(document.created_at))}
                </p>
                <Reading document={document} onRetry={() => readAgain(document.id)} />
              </div>
              <button
                type="button"
                onClick={() => remove(document)}
                aria-label={`Delete ${document.original_filename}`}
                title="Delete"
                className="icon-button -mt-1.5"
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

/** What Athena found in the PDF, or why it could not read it. */
function Reading({ document, onRetry }: { document: Document; onRetry: () => void }) {
  const { status, error_message, structure_source, sections } = document
  if (isWaiting(document))
    return <p className="mt-1 text-[13px] leading-5 text-soft">{status === 'uploaded' ? 'Waiting' : 'Reading'}</p>
  if (status === 'failed')
    return (
      <p className="mt-1 text-[13px] leading-5">
        {error_message}{' '}
        <button type="button" onClick={onRetry} className="cursor-pointer underline underline-offset-4">
          Try again
        </button>
      </p>
    )
  if (!sections.length)
    return <p className="mt-1 text-[13px] leading-5 text-soft">No chapters found</p>
  return (
    <details className="group mt-1 text-[13px] leading-5 text-soft">
      <summary className="-ml-1 flex w-fit cursor-pointer list-none items-center gap-0.5 rounded hover:text-ink [&::-webkit-details-marker]:hidden">
        <span className="transition-transform group-open:rotate-90 motion-reduce:transition-none">
          <Icon name="chevron" />
        </span>
        {sections.length} chapters
        {structure_source === 'headings' && ', found by text size'}
      </summary>
      <ol className="mt-1.5 mb-1 space-y-1">
        {sections.map(({ title, page_start }, index) => (
          <li key={index} className="flex justify-between gap-4">
            <span className="min-w-0 wrap-anywhere">{title}</span>
            <span className="shrink-0 text-muted tabular-nums">page {page_start}</span>
          </li>
        ))}
      </ol>
    </details>
  )
}
