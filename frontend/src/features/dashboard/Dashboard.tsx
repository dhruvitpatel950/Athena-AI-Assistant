import { useEffect, useState } from 'react'

type Costs = {
  calls: number
  unknown_calls: number
  input_tokens: number
  cached_tokens: number
  output_tokens: number
  paid_usd: number
  full_price_usd: number
}
type Report = { total: Costs; days: (Costs & { day: string })[] }

const focusRing =
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'
const quietButton = `cursor-pointer rounded-lg border border-slate-500 px-4 py-2 hover:bg-surface ${focusRing}`

// One answer can cost less than $0.0001, so show up to 6 decimals.
const dollars = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 6,
})
const count = new Intl.NumberFormat('en-US')
const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })

export default function Dashboard() {
  const [report, setReport] = useState<Report | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    fetch('/api/v1/costs')
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then(setReport, () => setFailed(true))
  }, [])

  return (
    <div className="min-h-dvh bg-background text-slate-200">
      <title>Dashboard | Athena</title>
      <header className="flex items-center gap-3 border-b border-surface px-4 py-3">
        <img src="/brand/athena-icon.png" alt="" width={32} height={32} className="rounded-md" />
        <p className="font-semibold tracking-widest">ATHENA</p>
        <a href="/" className={`ml-auto ${quietButton}`}>
          Open chat
        </a>
      </header>

      <main className="mx-auto max-w-4xl px-4 py-8">
        <h1 className="text-2xl font-semibold">OpenAI cost</h1>
        {failed ? (
          <div role="alert" className="mt-6 flex flex-wrap items-center gap-4">
            <p>Athena could not load the costs. Check that its database is running.</p>
            <button type="button" onClick={() => location.reload()} className={quietButton}>
              Try again
            </button>
          </div>
        ) : !report ? (
          <p role="status" className="mt-6 text-slate-400">
            Loading...
          </p>
        ) : report.days.length === 0 ? (
          <p className="mt-6">No costs yet. Ask Athena a question, then come back.</p>
        ) : (
          <CostReport {...report} />
        )}
      </main>
    </div>
  )
}

function CostReport({ total, days }: Report) {
  return (
    <>
      <p className="mt-1 text-slate-400">Since {date.format(new Date(days.at(-1)!.day))}</p>

      <dl className="mt-6 flex flex-wrap gap-x-16 gap-y-6">
        <div>
          <dt className="text-slate-400">You paid</dt>
          <dd className="mt-1 text-4xl font-semibold tabular-nums">
            {dollars.format(total.paid_usd)}
          </dd>
        </div>
        <div>
          <dt className="text-slate-400">Full price, without caching</dt>
          <dd className="mt-1 text-4xl tabular-nums">{dollars.format(total.full_price_usd)}</dd>
        </div>
      </dl>

      {total.unknown_calls > 0 && (
        <p className="mt-6 border-l-2 border-amber-400 pl-4">
          Not in the total: {count.format(total.unknown_calls)}{' '}
          {total.unknown_calls === 1 ? 'answer' : 'answers'} with an unknown cost. This happens when
          an answer is stopped, fails, or uses a model without a saved price.
        </p>
      )}

      <div className="mt-10 overflow-x-auto" role="region" aria-label="Cost for each day" tabIndex={0}>
        <table className="w-full text-right whitespace-nowrap tabular-nums">
          <thead className="text-sm text-slate-400">
            <tr className="border-b border-slate-500 *:px-3 *:py-2 *:font-medium *:first:pl-0 *:last:pr-0">
              <th scope="col" className="text-left">
                Day (UTC)
              </th>
              <th scope="col">Answers</th>
              <th scope="col">Input tokens</th>
              <th scope="col">From cache</th>
              <th scope="col">Output tokens</th>
              <th scope="col">Full price</th>
              <th scope="col">You paid</th>
            </tr>
          </thead>
          <tbody>
            {days.map((day) => (
              <tr
                key={day.day}
                className="border-b border-surface *:px-3 *:py-2.5 *:first:pl-0 *:last:pr-0"
              >
                <th scope="row" className="text-left font-normal">
                  {date.format(new Date(day.day))}
                </th>
                <td>{count.format(day.calls)}</td>
                <td>{count.format(day.input_tokens)}</td>
                <td>{count.format(day.cached_tokens)}</td>
                <td>{count.format(day.output_tokens)}</td>
                <td>{dollars.format(day.full_price_usd)}</td>
                <td className="font-semibold">{dollars.format(day.paid_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="mt-6 max-w-prose text-sm text-slate-400">
        Athena calculates these costs from the tokens that OpenAI reports and OpenAI's standard
        prices. They are not your OpenAI bill, and they do not include tax.
      </p>
    </>
  )
}
