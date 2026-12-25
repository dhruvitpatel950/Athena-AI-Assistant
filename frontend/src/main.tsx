import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import Chat from './features/chat/Chat'
import Dashboard from './features/dashboard/Dashboard'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/^\/dashboard\/?$/.test(location.pathname) ? <Dashboard /> : <Chat />}
  </StrictMode>,
)
