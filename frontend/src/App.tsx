import { type MouseEvent, useEffect, useRef, useState } from 'react'
import Icon from './components/Icon'
import Chat from './features/chat/Chat'
import Dashboard from './features/dashboard/Dashboard'
import Library from './features/library/Library'
import { type ChatError, type ConversationSummary, deleteConversation, listConversations } from './lib/chat'

type Screen = 'chat' | 'library' | 'dashboard'

const titles = { chat: 'Athena', library: 'Library | Athena', dashboard: 'Costs | Athena' }
const currentScreen = () =>
  (location.pathname.match(/^\/(library|dashboard)\/?$/)?.[1] ?? 'chat') as Screen
const chatId = () => Number(location.pathname.match(/^\/chat\/(\d+)\/?$/)?.[1]) || null
const chatPath = (id: number | null) => (id ? `/chat/${id}` : '/')

export default function App() {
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
        'flex h-9 min-w-0 items-center gap-2.5 rounded-lg px-3 text-sm text-soft transition-colors hover:text-ink aria-[current]:bg-panel aria-[current]:text-ink',
    }
  }

  return (
    <div className="flex h-dvh flex-col bg-background text-ink md:flex-row">
      <title>{titles[screen]}</title>

      <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line bg-deep px-3 md:h-auto md:w-60 md:flex-col md:items-stretch md:gap-6 md:border-r md:border-b-0 md:py-4">
        <div className="flex items-center gap-2.5 md:px-2">
          <img src="/brand/athena-icon.png" alt="Athena" width={28} height={28} className="size-7 rounded-md" />
          <span aria-hidden="true" className="hidden font-display font-medium md:inline">
            Athena
          </span>
        </div>

        <button
          type="button"
          onClick={newChat}
          className="button order-last ml-auto bg-transparent md:order-none md:ml-0 md:justify-start"
        >
          <Icon name="plus" />
          <span className="max-md:sr-only">New chat</span>
        </button>

        {/* A phone has no space for the icons. */}
        <nav aria-label="Screens" className="flex gap-0.5 max-md:*:px-2 max-md:[&_svg]:hidden md:flex-col">
          <a {...link(chatPath(chat.id), screen === 'chat')}>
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

        <button type="button" popoverTarget="chat-list" className="button bg-transparent md:hidden">
          <Icon name="list" />
          <span className="sr-only">Saved chats</span>
        </button>
        {/* On a phone this opens over the page. On a larger screen it is always visible. */}
        <nav
          ref={chatList}
          id="chat-list"
          popover="auto"
          aria-labelledby="chat-list-title"
          className="inset-x-3 top-16 bottom-auto m-0 max-h-[70dvh] w-auto overflow-y-auto rounded-xl border border-line bg-panel p-2 text-ink md:static md:block md:max-h-none md:min-h-0 md:flex-1 md:rounded-none md:border-0 md:bg-transparent md:p-0"
        >
          <h2 id="chat-list-title" className="px-3 pb-2 text-xs text-muted">
            Saved chats
          </h2>
          {listFailed ? (
            <div className="px-3 text-sm text-soft">
              <p>Athena could not load your chats.</p>
              <button type="button" onClick={loadList} className="button mt-3">
                Try again
              </button>
            </div>
          ) : conversations.length === 0 ? (
            <p className="px-3 text-sm text-muted">No chats yet</p>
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
                    className="absolute top-0.5 right-0.5 flex size-8 cursor-pointer items-center justify-center rounded-md text-muted transition-colors group-hover:opacity-100 hover:text-ink focus-visible:opacity-100 pointer-fine:opacity-0"
                  >
                    <Icon name="delete" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </nav>
      </header>

      <div className="relative min-h-0 min-w-0 flex-1">
        {/* The chat stays in the page, so its messages and scroll position are not lost. */}
        <div className={`absolute inset-0 ${screen === 'chat' ? '' : 'invisible'}`}>
          <Chat key={chat.number} id={chat.id} onStarted={started} />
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
