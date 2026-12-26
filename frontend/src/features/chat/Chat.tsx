import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { ChatError, getConversation, type Message, type Source, streamChat } from '../../lib/chat'
import Icon from '../../components/Icon'
import Mark from '../../components/Mark'
import Answer from './Answer'

const column = 'mx-auto w-full max-w-[720px] px-4'
const roundButton =
  'flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-full bg-ink text-sheet transition-opacity hover:opacity-80 disabled:cursor-not-allowed disabled:bg-fill-strong disabled:text-muted disabled:opacity-100 max-md:size-10'

type Props = {
  name: string
  id: number | null // empty until Athena saves the first message
  onStarted: (id: number) => void
}

export default function Chat({ name, id, onStarted }: Props) {
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(id !== null)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState<ChatError | null>(null)
  const [searching, setSearching] = useState(false)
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
    const sources: Source[] = []
    setSearching(false)
    followAnswer.current = true
    setError(null)
    setRequest(controller)
    setMessages(history)
    try {
      await streamChat(
        { conversation_id: id, content },
        {
          started: (startedId) => {
            questionSaved.current = true
            onStarted(startedId)
          },
          token: (text) => {
            answer += text
            setSearching(false)
            setMessages([...history, { role: 'assistant', content: answer, sources: [...sources] }])
          },
          source: (source) => sources.push(source),
          tool: () => setSearching(true),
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
  const waiting = request && (searching || messages.at(-1)?.role === 'user')

  return (
    <main className={`flex h-full flex-col ${empty ? 'justify-center' : ''}`}>
      <h1 className="sr-only">Chat</h1>
      {empty ? (
        <div className={`${column} pb-6`}>
          <Mark className="-ml-0.5 size-10" />
          <h2 className="title mt-5 wrap-break-word">How can I help, {name}?</h2>
          <p className="mt-2 text-[15px] leading-6 text-soft">
            Ask about the PDFs in your library, or anything else. Athena cannot search the web yet.
          </p>
        </div>
      ) : (
        <div
          ref={page}
          onScroll={({ currentTarget: el }) => {
            followAnswer.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
          }}
          className="flex-1 overflow-y-auto py-8 [scrollbar-gutter:stable_both-edges]"
        >
          <div className={`${column} flex flex-col gap-8`}>
            {loading && !error && (
              <p role="status" className="text-soft">
                Loading
              </p>
            )}

            {messages.map((message, index) =>
              message.role === 'user' ? (
                <section key={index} className="max-w-[85%] self-end rounded-[18px] bg-fill px-4 py-2.5">
                  <h2 className="sr-only">You</h2>
                  <p className="text-[15px] leading-6 wrap-break-word whitespace-pre-wrap">{message.content}</p>
                </section>
              ) : (
                <section key={index}>
                  <h2 className="sr-only">Athena</h2>
                  <Answer content={message.content} sources={message.sources} />
                </section>
              ),
            )}

            {waiting && (
              <p className="animate-pulse text-[15px] leading-6 text-muted motion-reduce:animate-none">
                {searching ? 'Searching your documents' : 'Thinking'}
              </p>
            )}

            {error && (
              <div
                role="alert"
                className="notice"
              >
                <p>{error.message}</p>
                {error.retryable && (
                  <button type="button" onClick={loading ? load : retry} className="button">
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
        <div className="flex items-end gap-2 rounded-[22px] border border-line bg-raised p-1.5 shadow-field transition-colors focus-within:border-ink/35">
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
            className="field-sizing-content max-h-48 min-h-8 flex-1 resize-none bg-transparent px-3 py-1 text-[15px] leading-6 max-md:py-2 max-md:text-base outline-none placeholder:text-muted"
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
        <p className="mt-2.5 text-center text-xs text-muted">
          Your messages, and the passages Athena finds for them, go to an online AI provider. Athena can make mistakes.
        </p>
      </form>
    </main>
  )
}
