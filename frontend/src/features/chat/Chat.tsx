import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { ChatError, type Message, streamChat } from '../../lib/chat'
import Answer from './Answer'

const focusRing =
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'
const primaryButton = `cursor-pointer rounded-lg bg-primary px-5 py-2.5 font-medium text-background hover:bg-blue-300 disabled:cursor-not-allowed disabled:opacity-50 ${focusRing}`
const quietButton = `cursor-pointer rounded-lg border border-slate-500 px-4 py-2 hover:bg-surface ${focusRing}`

export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [error, setError] = useState<ChatError | null>(null)
  const [request, setRequest] = useState<AbortController | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const page = useRef<HTMLElement>(null)
  const followAnswer = useRef(true)

  // Follow the answer, unless the user scrolled up to read.
  useEffect(() => {
    if (followAnswer.current) page.current?.scrollTo(0, page.current.scrollHeight)
  }, [messages, error])

  async function ask(history: Message[]) {
    const controller = new AbortController()
    let answer = ''
    followAnswer.current = true
    setError(null)
    setRequest(controller)
    setMessages(history)
    try {
      await streamChat(
        history,
        (text) => {
          answer += text
          setMessages([...history, { role: 'assistant', content: answer }])
        },
        controller.signal,
      )
    } catch (e) {
      setError(e as ChatError)
    }
    setRequest(null)
    input.current?.focus()
  }

  function send(event?: FormEvent) {
    event?.preventDefault()
    const content = draft.trim()
    if (!content || request) return
    setDraft('')
    ask([...messages, { role: 'user', content }])
  }

  function retry() {
    ask(messages.slice(0, messages.findLastIndex((m) => m.role === 'user') + 1))
  }

  function sendOnEnter(event: KeyboardEvent) {
    // isComposing: Enter can also confirm a word in some keyboard languages.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      send()
    }
  }

  function newChat() {
    setMessages([])
    setError(null)
    input.current?.focus()
  }

  const waiting = request && messages.at(-1)?.role === 'user'

  return (
    <div className="flex h-dvh flex-col bg-background text-slate-200">
      <header className="flex items-center gap-3 border-b border-surface px-4 py-3">
        <img src="/brand/athena-icon.png" alt="" width={32} height={32} className="rounded-md" />
        <h1 className="font-semibold tracking-widest">ATHENA</h1>
        {messages.length > 0 && (
          <button type="button" onClick={newChat} disabled={!!request} className={`ml-auto ${quietButton} disabled:cursor-not-allowed disabled:opacity-50`}>
            New chat
          </button>
        )}
      </header>

      <main
        ref={page}
        onScroll={({ currentTarget: el }) => {
          followAnswer.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
        }}
        className="flex-1 overflow-y-auto px-4 py-6"
      >
        <div className="mx-auto flex min-h-full max-w-3xl flex-col gap-6">
          {messages.length === 0 && (
            <div className="m-auto text-center">
              {/* The mask hides the edges of the preview image. Remove it when the SVG logo exists. */}
              <img
                src="/brand/athena-logo.png"
                alt=""
                width={656}
                height={408}
                className="mx-auto h-auto w-full max-w-md mask-x-from-90% mask-y-from-90%"
              />
              <p className="mt-6 text-lg">What can I help you with?</p>
            </div>
          )}

          {messages.map((message, index) =>
            message.role === 'user' ? (
              <section key={index} className="max-w-[85%] self-end rounded-lg bg-surface px-4 py-3">
                <h2 className="sr-only">You</h2>
                <p className="wrap-break-word whitespace-pre-wrap">{message.content}</p>
              </section>
            ) : (
              <section key={index}>
                <h2 className="sr-only">Athena</h2>
                <Answer content={message.content} />
              </section>
            ),
          )}

          {waiting && <p className="text-slate-400">Athena is thinking...</p>}

          {error && (
            <div role="alert" className="flex flex-wrap items-center gap-4 border-l-2 border-amber-400 pl-4">
              <p>{error.message}</p>
              {error.retryable && (
                <button type="button" onClick={retry} className={quietButton}>
                  Try again
                </button>
              )}
            </div>
          )}
        </div>
      </main>

      <p role="status" className="sr-only">
        {request ? 'Athena is answering.' : messages.length > 0 && !error && 'The answer is complete.'}
      </p>

      <form onSubmit={send} className="mx-auto w-full max-w-3xl px-4 pb-4">
        <div className="flex items-end gap-3">
          <textarea
            ref={input}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={sendOnEnter}
            aria-label="Message to Athena"
            placeholder="Ask Athena anything..."
            autoFocus
            rows={1}
            maxLength={50000}
            className={`field-sizing-content max-h-48 min-h-11 flex-1 resize-none rounded-lg border border-slate-500 bg-surface px-4 py-2.5 placeholder:text-slate-400 ${focusRing}`}
          />
          {request ? (
            <button type="button" onClick={() => request.abort()} className={primaryButton}>
              Stop
            </button>
          ) : (
            <button type="submit" disabled={!draft.trim()} className={primaryButton}>
              Send
            </button>
          )}
        </div>
        <p className="mt-2 text-center text-xs text-slate-400">
          Your messages go to OpenAI. Athena can make mistakes.
        </p>
      </form>
    </div>
  )
}
