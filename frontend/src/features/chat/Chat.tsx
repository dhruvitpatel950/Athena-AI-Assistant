import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { ChatError, getConversation, type Message, streamChat } from '../../lib/chat'
import Crescent from '../../components/Crescent'
import Icon from '../../components/Icon'
import Answer from './Answer'

const column = 'mx-auto w-full max-w-3xl px-4'
const answerRow = 'grid grid-cols-[18px_minmax(0,1fr)] gap-x-3'
const roundButton =
  'flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-lg bg-primary text-background transition-colors hover:bg-blue-300 disabled:cursor-not-allowed disabled:bg-surface disabled:text-muted'

type Props = {
  id: number | null // empty until Athena saves the first message
  onStarted: (id: number) => void
}

export default function Chat({ id, onStarted }: Props) {
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(id !== null)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState<ChatError | null>(null)
  const [request, setRequest] = useState<AbortController | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const page = useRef<HTMLDivElement>(null)
  const followAnswer = useRef(true)
  const questionSaved = useRef(true)

  function load() {
    if (id === null) return
    setError(null)
    getConversation(id).then(({ messages }) => {
      setMessages(messages.filter((message) => message.content))
      setLoading(false)
      if (messages.at(-1)?.status === 'incomplete') {
        setError(new ChatError('This answer is not complete.'))
      }
    }, setError)
  }
  // Only when the chat opens: a new chat gets its ID later, and already shows its messages.
  useEffect(load, [])

  // Follow the answer, unless the user scrolled up to read.
  useEffect(() => {
    if (followAnswer.current) page.current?.scrollTo(0, page.current.scrollHeight)
  }, [messages, error])

  // A new chat replaces this one, so stop an answer that nobody can see.
  useEffect(() => () => request?.abort(), [request])

  async function ask(history: Message[], content: string | null) {
    const controller = new AbortController()
    let answer = ''
    followAnswer.current = true
    setError(null)
    setRequest(controller)
    setMessages(history)
    try {
      await streamChat(
        { conversation_id: id, content },
        (startedId) => {
          questionSaved.current = true
          onStarted(startedId)
        },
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
    if (!content || request || loading) return
    setDraft('')
    questionSaved.current = false
    ask([...messages, { role: 'user', content }], content)
  }

  function retry() {
    const history = messages.slice(0, messages.findLastIndex((m) => m.role === 'user') + 1)
    ask(history, questionSaved.current ? null : history.at(-1)!.content)
  }

  function sendOnEnter(event: KeyboardEvent) {
    // isComposing: Enter can also confirm a word in some keyboard languages.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      send()
    }
  }

  const empty = messages.length === 0 && !loading
  const waiting = request && messages.at(-1)?.role === 'user'

  return (
    <main className={`flex h-full flex-col ${empty ? 'justify-center' : ''}`}>
      <h1 className="sr-only">Chat</h1>
      {empty ? (
        <div className={`${column} pb-6`}>
          {/* The blend hides the dark background of the preview image. Remove it when the SVG logo exists. */}
          <img
            src="/brand/athena-logo.png"
            alt=""
            className="-ml-4 h-[180px] w-[176px] object-cover object-[50%_0%] mask-x-from-80% mask-y-from-90% mix-blend-lighten [object-view-box:inset(0_32%_31%_29%)]"
          />
          <h2 className="mt-6 font-display text-3xl font-medium">Ask Athena</h2>
          <p className="mt-3 max-w-lg leading-6 text-soft">
            Athena runs on this machine and answers with an online AI model. It cannot read your
            documents or search the web yet.
          </p>
        </div>
      ) : (
        <div
          ref={page}
          onScroll={({ currentTarget: el }) => {
            followAnswer.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
          }}
          className="flex-1 overflow-y-auto py-8"
        >
          <div className={`${column} flex flex-col gap-8`}>
            {loading && !error && (
              <p role="status" className="text-soft">
                Loading
              </p>
            )}

            {messages.map((message, index) =>
              message.role === 'user' ? (
                <section key={index} className="max-w-[85%] self-end rounded-xl bg-surface px-4 py-3">
                  <h2 className="sr-only">You</h2>
                  <p className="leading-6 wrap-break-word whitespace-pre-wrap">{message.content}</p>
                </section>
              ) : (
                <section key={index} className={answerRow}>
                  <h2 className="sr-only">Athena</h2>
                  <div className="pt-[5px]">
                    <Crescent working={!!request && index === messages.length - 1} />
                  </div>
                  <Answer content={message.content} />
                </section>
              ),
            )}

            {waiting && (
              <div className={answerRow}>
                <div className="pt-[5px]">
                  <Crescent working />
                </div>
                <p className="leading-7 text-soft">Thinking</p>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-panel py-3 pr-3 pl-4"
              >
                <p>{error.message}</p>
                {error.retryable && (
                  <button type="button" onClick={loading ? load : retry} className="button bg-surface">
                    Try again
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      <p role="status" className="sr-only">
        {request ? 'Athena is answering.' : !empty && !loading && !error && 'The answer is complete.'}
      </p>

      <form onSubmit={send} className={`${column} pb-4`}>
        <div className="flex items-end gap-2 rounded-2xl border border-line bg-panel p-2 transition-colors focus-within:border-primary">
          <textarea
            ref={input}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={sendOnEnter}
            aria-label="Message to Athena"
            placeholder="Write a message"
            autoFocus
            rows={1}
            maxLength={50000}
            className="field-sizing-content max-h-48 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 leading-6 outline-none placeholder:text-muted"
          />
          {request ? (
            <button type="button" onClick={() => request.abort()} aria-label="Stop" title="Stop" className={roundButton}>
              <Icon name="stop" />
            </button>
          ) : (
            <button type="submit" disabled={!draft.trim() || loading} aria-label="Send" title="Send" className={roundButton}>
              <Icon name="send" />
            </button>
          )}
        </div>
        <p className="mt-3 px-2 text-xs text-muted">
          Your messages go to an online AI provider. Athena can make mistakes.
        </p>
      </form>
    </main>
  )
}
