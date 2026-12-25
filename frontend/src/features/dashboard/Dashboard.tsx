import { useEffect, useState } from 'react'
import type { CostReport } from '../../lib/costs'
import CostChart from './CostChart'

const count = new Intl.NumberFormat('en-US')
const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })

export default function Dashboard() {
  const [report, setReport] = useState<CostReport | null>(null)
  const [failed, setFailed] = useState(false)

  function load() {
    setFailed(false)
    fetch('/api/v1/costs')
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then(setReport, () => setFailed(true))
  }
  useEffect(load, [])

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 md:px-8 md:py-10">
      <h1 className="font-display text-3xl font-medium">Costs</h1>
      {failed ? (
        <div
          role="alert"
          className="mt-8 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-panel py-3 pr-3 pl-4"
        >
          <p>Athena could not load the costs. Check that its database is running.</p>
          <button type="button" onClick={load} className="button bg-surface">
            Try again
          </button>
        </div>
      ) : !report ? (
        <p role="status" className="mt-2 text-soft">
          Loading
        </p>
      ) : report.days.length === 0 ? (
        <p className="mt-2 text-soft">No costs yet. They appear here after your first question.</p>
      ) : (
        <Report {...report} />
      )}
    </main>
  )
}

function Report({ total, days }: CostReport) {
  // One answer can cost less than $0.0001, so a small total needs more decimals.
  const digits = total.full_price_usd < 0.01 ? 6 : 4
  const dollars = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })

  return (
    <>
      <p className="mt-2 text-soft">
        What Athena has spent on OpenAI since {date.format(new Date(days.at(-1)!.day))}
      </p>

      <dl className="mt-8 flex flex-wrap items-baseline-last gap-x-14 gap-y-6 tabular-nums">
        <div>
          <dt className="text-sm text-soft">You paid</dt>
          <dd className="mt-2 font-display text-5xl font-medium tracking-tight max-sm:text-4xl">
            {dollars.format(total.paid_usd)}
          </dd>
        </div>
        <div>
          <dt className="text-sm text-soft">Full price, without caching</dt>
          <dd className="mt-2 text-xl">{dollars.format(total.full_price_usd)}</dd>
        </div>
        <div>
          <dt className="text-sm text-soft">Answers</dt>
          <dd className="mt-2 text-xl">{count.format(total.calls)}</dd>
        </div>
      </dl>

      {total.unknown_calls > 0 && (
        <p className="mt-6 max-w-prose text-sm leading-6 text-soft">
          <span className="text-ink">
            {count.format(total.unknown_calls)} {total.unknown_calls === 1 ? 'answer is' : 'answers are'}{' '}
            not in the total.
          </span>{' '}
          The cost is unknown when an answer is stopped, fails, or uses a model without a saved
          price.
        </p>
      )}

      <CostChart days={days} dollars={dollars} date={date} />

      <h2 className="mt-12 font-display font-medium">Every day</h2>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Cost for each day" tabIndex={0}>
        <table className="w-full text-right text-sm whitespace-nowrap tabular-nums">
          <thead className="text-muted">
            <tr className="border-b border-line *:h-10 *:px-3 *:font-normal *:first:pl-0 *:last:pr-0">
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
          <tbody className="text-soft">
            {days.map((day) => (
              <tr
                key={day.day}
                className="border-b border-line *:h-11 *:px-3 *:first:pl-0 *:last:pr-0 last:border-0"
              >
                <th scope="row" className="text-left font-normal text-ink">
                  {date.format(new Date(day.day))}
                </th>
                <td>{count.format(day.calls)}</td>
                <td>{count.format(day.input_tokens)}</td>
                <td>{count.format(day.cached_tokens)}</td>
                <td>{count.format(day.output_tokens)}</td>
                <td>{dollars.format(day.full_price_usd)}</td>
                <td className="text-ink">{dollars.format(day.paid_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="mt-6 max-w-prose text-sm leading-6 text-muted">
        Athena calculates these costs from the tokens that OpenAI reports and OpenAI's standard
        prices. They are not your OpenAI bill, and they do not include tax.
      </p>
    </>
  )
}
