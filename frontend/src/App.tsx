import { useEffect, useState } from 'react'

type Status = 'checking' | 'ready' | 'unavailable'

const messages: Record<Status, string> = {
  checking: 'Connecting to Athena...',
  ready: 'Athena is ready.',
  unavailable: 'Athena is not available. Check that the backend is running.',
}

async function checkHealth(): Promise<Status> {
  try {
    const response = await fetch('/health', { signal: AbortSignal.timeout(5000) })
    return response.ok ? 'ready' : 'unavailable'
  } catch {
    return 'unavailable'
  }
}

export default function App() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    checkHealth().then(setStatus)
  }, [])

  function retry() {
    setStatus('checking')
    checkHealth().then(setStatus)
  }

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-8 bg-background p-6 text-center text-slate-200">
      <h1>
        {/* The mask hides the edges of the preview image. Remove it when the SVG logo exists. */}
        <img
          src="/brand/athena-logo.png"
          alt="Athena: Your Personal AI Operating System"
          width={656}
          height={408}
          className="h-auto w-full max-w-[656px] mask-x-from-90% mask-y-from-90%"
        />
      </h1>
      <p role="status">{messages[status]}</p>
      {status === 'unavailable' && (
        <button
          type="button"
          onClick={retry}
          className="cursor-pointer rounded-lg bg-primary px-5 py-2.5 font-medium text-background hover:bg-blue-300 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary"
        >
          Try again
        </button>
      )}
    </main>
  )
}
