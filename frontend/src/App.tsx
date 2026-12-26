import { type MouseEvent, useEffect, useRef, useState } from 'react'
import Icon from './components/Icon'
import Mark from './components/Mark'
import Chat from './features/chat/Chat'
import Dashboard from './features/dashboard/Dashboard'
import Library from './features/library/Library'
import Login from './features/login/Login'
import { getUser, logOut, type User } from './lib/auth'
import { type ChatError, type ConversationSummary, deleteConversation, listConversations } from './lib/chat'

type Screen = 'chat' | 'library' | 'dashboard'

const titles = { chat: 'Athena', library: 'Library | Athena', dashboard: 'Costs | Athena' }
const currentScreen = () =>
  (location.pathname.match(/^\/(library|dashboard)\/?$/)?.[1] ?? 'chat') as Screen
const chatId = () => Number(location.pathname.match(/^\/chat\/(\d+)\/?$/)?.[1]) || null
const chatPath = (id: number | null) => (id ? `/chat/${id}` : '/')

export default function App() {
  const [user, setUser] = useState<User | null>()
  const [failed, setFailed] = useState(false)

  function load() {
    setFailed(false)
    getUser().then(setUser, () => setFailed(true))
  }
  useEffect(load, [])

  if (user) return <Workspace name={user.name} />
  if (user === null) return <Login onLogin={setUser} />
  return (
    <main className="min-h-dvh bg-sheet p-4 text-ink">
      {failed && (
        <div role="alert" className="notice mx-auto max-w-[720px]">
          <p>Athena is not available. Check that it is running.</p>
          <button type="button" onClick={load} className="button">
            Try again
          </button>
        </div>
      )}
    </main>
  )
}

function Workspace({ name }: User) {
  const [screen, setScreen] = useState(currentScreen)
  // A new number opens the chat again. The ID alone cannot do that: a new chat gets it later.
  const [chat, setChat] = useState(() => ({ number: 0, id: chatId() }))
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [listFailed, setListFailed] = useState(false)
  const chatList = useRef<HTMLElement>(null)

  function loadList() {
    listConversations().then(
      (list) => {
        setConversations(list)
        setListFailed(false)
      },
      () => setListFailed(true),
    )
  }
  useEffect(loadList, [])

  function update() {
    setScreen(currentScreen())
    if (currentScreen() !== 'chat') return
    const id = chatId()
    setChat((chat) => (chat.id === id ? chat : { number: chat.number + 1, id }))
  }

  useEffect(() => {
    addEventListener('popstate', update)
    return () => removeEventListener('popstate', update)
  }, [])

  function open(path: string) {
    if (location.pathname !== path) history.pushState(null, '', path)
    update()
    chatList.current?.hidePopover() // open only on a phone
  }

  function newChat() {
    setChat((chat) => ({ number: chat.number + 1, id: null }))
    open('/')
  }

  function started(id: number) {
    if (currentScreen() === 'chat') history.replaceState(null, '', chatPath(id))
    setChat((chat) => ({ ...chat, id }))
    loadList()
  }

  async function remove({ id, title }: ConversationSummary) {
    if (!confirm(`Delete "${title}"? You cannot undo this.`)) return
    try {
      await deleteConversation(id)
    } catch (error) {
      // Not retryable: it is already deleted, for example in another tab.
      if ((error as ChatError).retryable) return alert('Athena could not delete the chat. Try again.')
    }
    loadList()
    if (chatId() === id) history.replaceState(null, '', '/')
    setChat((chat) => (chat.id === id ? { number: chat.number + 1, id: null } : chat))
  }

  function link(path: string, current: boolean) {
    return {
      href: path,
      'aria-current': current ? ('page' as const) : undefined,
      onClick: (event: MouseEvent) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return // open in a new tab or window
        event.preventDefault()
        open(path)
      },
      className:
        'flex h-8 min-w-0 items-center gap-2 rounded-lg px-2 text-[13px] text-soft transition-colors hover:bg-fill aria-[current]:bg-fill-strong aria-[current]:font-medium aria-[current]:text-ink max-md:h-10 max-md:text-sm',
    }
  }

  async function leave() {
    try {
      await logOut()
    } catch {
      return alert('Athena could not log you out. Try again.')
    }
    location.replace('/') // a new page, so nothing of this user stays in the tab
  }

  // Larger screens show the list of chats, so mark only the open chat there.
  const chatLink = link(chatPath(chat.id), screen === 'chat')

  return (
    <div className="flex h-dvh flex-col bg-window text-ink md:flex-row">
      <title>{titles[screen]}</title>

      <header className="flex h-14 shrink-0 items-center gap-2 px-3 md:relative md:h-auto md:w-60 md:flex-col md:items-stretch md:gap-5 md:pt-4 md:pb-2">
        <div className="flex items-center gap-2 md:h-8 md:px-2">
          <Mark className="size-5" />
          <span className="text-[15px] font-semibold tracking-[-0.01em] max-md:sr-only">Athena</span>
        </div>

        <button
          type="button"
          onClick={newChat}
          aria-label="New chat"
          title="New chat"
          className="icon-button order-last md:absolute md:top-4 md:right-3 md:order-none"
        >
          <Icon name="compose" />
        </button>

        {/* A phone has no space for the icons. */}
        <nav aria-label="Screens" className="flex gap-0.5 max-md:*:px-2 max-md:[&_svg]:hidden md:flex-col">
          <a {...chatLink} className={`${chatLink.className} ${chat.id ? 'md:not-hover:bg-transparent!' : ''}`}>
            <Icon name="chat" />
            Chat
          </a>
          <a {...link('/library', screen === 'library')}>
            <Icon name="library" />
            Library
          </a>
          <a {...link('/dashboard', screen === 'dashboard')}>
            <Icon name="costs" />
            Costs
          </a>
        </nav>

        <button type="button" popoverTarget="chat-list" className="icon-button ml-auto md:hidden">
          <Icon name="list" />
          <span className="sr-only">Saved chats and account</span>
        </button>
        {/* On a phone this opens over the page. On a larger screen it is always visible. */}
        <nav
          ref={chatList}
          id="chat-list"
          popover="auto"
          aria-labelledby="chat-list-title"
          className="inset-x-3 top-16 bottom-auto m-0 max-h-[70dvh] w-auto flex-col rounded-xl border border-line bg-raised p-2 text-ink shadow-field open:flex md:static md:flex md:max-h-none md:min-h-0 md:flex-1 md:rounded-none md:border-0 md:bg-transparent md:p-0 md:shadow-none"
        >
          <div className="min-h-0 flex-1 overflow-y-auto">
            <h2 id="chat-list-title" className="px-2 pb-1.5 text-xs font-medium text-muted">
              Saved chats
            </h2>
            {listFailed ? (
              <div className="px-2 text-[13px] leading-5 text-soft">
                <p>Athena could not load your chats.</p>
                <button type="button" onClick={loadList} className="button mt-3">
                  Try again
                </button>
              </div>
            ) : conversations.length === 0 ? (
              <p className="px-2 text-[13px] text-muted">No chats yet</p>
            ) : (
              <ul className="flex flex-col gap-0.5">
                {conversations.map((conversation) => (
                  <li key={conversation.id} className="group relative">
                    <a {...link(chatPath(conversation.id), screen === 'chat' && conversation.id === chat.id)}>
                      <span className="truncate pr-6">{conversation.title}</span>
                    </a>
                    <button
                      type="button"
                      onClick={() => remove(conversation)}
                      aria-label={`Delete ${conversation.title}`}
                      title="Delete"
                      className="icon-button absolute top-0 right-0 hover:bg-transparent group-hover:opacity-100 focus-visible:opacity-100 pointer-fine:opacity-0"
                    >
                      <Icon name="delete" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="mt-2 flex items-center gap-2 border-t border-line pt-2 pl-2">
            <span className="min-w-0 flex-1 truncate text-[13px] font-medium">{name}</span>
            <button type="button" onClick={leave} aria-label="Log out" title="Log out" className="icon-button">
              <Icon name="logout" />
            </button>
          </div>
        </nav>
      </header>

      <div className="relative min-h-0 min-w-0 flex-1 overflow-hidden bg-sheet max-md:border-t max-md:border-line md:my-2 md:mr-2 md:rounded-xl md:border md:border-line md:shadow-sheet">
        {/* The chat stays in the page, so its messages and scroll position are not lost. */}
        <div className={`absolute inset-0 ${screen === 'chat' ? '' : 'invisible'}`}>
          <Chat key={chat.number} name={name} id={chat.id} onStarted={started} />
        </div>
        {screen !== 'chat' && (
          <div className="absolute inset-0 overflow-y-auto">
            {screen === 'library' ? <Library /> : <Dashboard />}
          </div>
        )}
      </div>
    </div>
  )
}
