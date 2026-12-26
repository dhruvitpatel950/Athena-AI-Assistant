import { type FormEvent, useState } from 'react'
import Mark from '../../components/Mark'
import { logIn, type User } from '../../lib/auth'

const field =
  'mt-1.5 block h-10 w-full rounded-lg border border-line bg-raised px-3 text-[15px] max-md:h-11 max-md:text-base'

export default function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [isNew, setIsNew] = useState(false)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    setError('')
    setSending(true)
    try {
      onLogin(await logIn(isNew ? 'register' : 'login', fields))
    } catch (e) {
      setError((e as Error).message)
      setSending(false)
    }
  }

  return (
    <main className="flex min-h-dvh items-center justify-center bg-window p-4 text-ink">
      <title>{isNew ? 'Create an account | Athena' : 'Log in | Athena'}</title>
      <div className="w-full max-w-[380px] rounded-xl border border-line bg-sheet p-8 shadow-sheet max-md:p-6">
        <Mark className="-ml-0.5 size-10" />
        <h1 className="title mt-5">{isNew ? 'Create an account' : 'Log in to Athena'}</h1>
        <p className="mt-2 text-sm leading-6 text-soft">
          {isNew ? 'Athena becomes your personal assistant.' : 'Your personal assistant.'}
        </p>

        <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
          <label className="text-[13px] font-medium">
            {isNew ? 'Username' : 'Username or email'}
            <input
              name={isNew ? 'username' : 'login'}
              autoComplete="username"
              required
              maxLength={isNew ? 50 : 254}
              autoFocus
              className={field}
            />
          </label>
          {isNew && (
            <>
              <p className="-mt-2 text-[13px] text-muted">Athena calls you by this name.</p>
              <label className="text-[13px] font-medium">
                Email
                <input name="email" type="email" autoComplete="email" required maxLength={254} className={field} />
              </label>
            </>
          )}
          <label className="text-[13px] font-medium">
            Password
            <input
              name="password"
              type="password"
              autoComplete={isNew ? 'new-password' : 'current-password'}
              required
              minLength={8}
              maxLength={128}
              className={field}
            />
          </label>
          {isNew && <p className="-mt-2 text-[13px] text-muted">Use 8 or more characters.</p>}
          {error && (
            <p role="alert" className="rounded-lg bg-fill px-3 py-2 text-sm">
              {error}
            </p>
          )}
          <button
            type="submit"
            disabled={sending}
            className="h-10 cursor-pointer rounded-lg bg-ink text-sm font-medium text-sheet transition-opacity hover:opacity-80 disabled:cursor-wait disabled:opacity-60 max-md:h-11"
          >
            {isNew ? 'Create account' : 'Log in'}
          </button>
        </form>

        <p className="mt-6 text-[13px] text-soft">
          {isNew ? 'Do you have an account?' : 'Are you new here?'}{' '}
          <button
            type="button"
            onClick={() => {
              setIsNew(!isNew)
              setError('')
            }}
            className="cursor-pointer font-medium text-ink underline underline-offset-2"
          >
            {isNew ? 'Log in' : 'Create an account'}
          </button>
        </p>
      </div>
    </main>
  )
}
