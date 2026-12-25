import { type MouseEvent, useEffect, useState } from 'react'
import Icon from './components/Icon'
import Chat from './features/chat/Chat'
import Dashboard from './features/dashboard/Dashboard'

const isDashboard = () => /^\/dashboard\/?$/.test(location.pathname)

export default function App() {
  const [dashboard, setDashboard] = useState(isDashboard)
  const [chatNumber, setChatNumber] = useState(0)

  useEffect(() => {
    const update = () => setDashboard(isDashboard())
    addEventListener('popstate', update)
    return () => removeEventListener('popstate', update)
  }, [])

  function open(path: string) {
    if (location.pathname !== path) history.pushState(null, '', path)
    setDashboard(isDashboard())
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
        'flex h-9 items-center gap-2.5 rounded-lg px-3 text-sm text-soft transition-colors hover:text-ink aria-[current]:bg-panel aria-[current]:text-ink',
    }
  }

  return (
    <div className="flex h-dvh flex-col bg-background text-ink md:flex-row">
      <title>{dashboard ? 'Costs | Athena' : 'Athena'}</title>

      <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line bg-deep px-3 md:h-auto md:w-60 md:flex-col md:items-stretch md:gap-6 md:border-r md:border-b-0 md:py-4">
        <div className="flex items-center gap-2.5 md:px-2">
          <img src="/brand/athena-icon.png" alt="Athena" width={28} height={28} className="size-7 rounded-md" />
          <span aria-hidden="true" className="hidden font-display font-medium md:inline">
            Athena
          </span>
        </div>

        <button
          type="button"
          onClick={() => {
            setChatNumber(chatNumber + 1)
            open('/')
          }}
          className="button order-last ml-auto bg-transparent md:order-none md:ml-0 md:justify-start"
        >
          <Icon name="plus" />
          New chat
        </button>

        <nav aria-label="Screens" className="flex gap-0.5 md:flex-col">
          <a {...link('/', !dashboard)}>
            <Icon name="chat" />
            Chat
          </a>
          <a {...link('/dashboard', dashboard)}>
            <Icon name="costs" />
            Costs
          </a>
        </nav>
      </header>

      <div className="relative min-h-0 min-w-0 flex-1">
        {/* The chat stays in the page, so its messages and scroll position are not lost. */}
        <div className={`absolute inset-0 ${dashboard ? 'invisible' : ''}`}>
          <Chat key={chatNumber} />
        </div>
        {dashboard && (
          <div className="absolute inset-0 overflow-y-auto">
            <Dashboard />
          </div>
        )}
      </div>
    </div>
  )
}
