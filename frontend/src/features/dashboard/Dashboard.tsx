import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import type { CostReport } from '../../lib/costs'
import CostChart from './CostChart'

const count = new Intl.NumberFormat('en-US')
const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })

export default function Dashboard() {
  const [report, setReport] = useState<CostReport | null>(null)
  const [failed, setFailed] = useState(false)

  function load() {
    setFailed(false)
    api('/api/v1/costs')
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then(setReport, () => setFailed(true))
  }
  useEffect(load, [])

  return (
    <main className="mx-auto max-w-[800px] px-4 py-6 md:px-8 md:py-10">
      <h1 className="title">Costs</h1>
      {failed ? (
        <div
          role="alert"
          className="notice mt-6"
        >
          <p>Athena could not load the costs. Check that its database is running.</p>
          <button type="button" onClick={load} className="button">
            Try again
          </button>
        </div>
      ) : !report ? (
        <p role="status" className="mt-1.5 text-sm text-soft">
          Loading
        </p>
      ) : report.days.length === 0 ? (
        <p className="mt-1.5 text-sm text-soft">No costs yet. They appear here after your first question.</p>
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
      <p className="mt-1.5 text-sm text-soft">
        What Athena has spent on AI models since {date.format(new Date(days.at(-1)!.day))}
      </p>

      <dl className="group-box mt-6 grid tabular-nums sm:grid-cols-3 max-sm:divide-y sm:divide-x divide-line *:px-5 *:py-4">
        <div>
          <dt className="text-[13px] text-muted">You paid</dt>
          <dd className="mt-1 text-[22px] leading-7 font-semibold tracking-[-0.01em]">
            {dollars.format(total.paid_usd)}
          </dd>
        </div>
        <div>
          <dt className="text-[13px] text-muted">Full price, without caching</dt>
          <dd className="mt-1 text-[22px] leading-7 tracking-[-0.01em]">{dollars.format(total.full_price_usd)}</dd>
        </div>
        <div>
          <dt className="text-[13px] text-muted">Requests</dt>
          <dd className="mt-1 text-[22px] leading-7 tracking-[-0.01em]">{count.format(total.calls)}</dd>
        </div>
      </dl>

      {total.unknown_calls > 0 && (
        <p className="mt-4 max-w-prose text-[13px] leading-5 text-soft">
          <span className="text-ink">
            {count.format(total.unknown_calls)} {total.unknown_calls === 1 ? 'request is' : 'requests are'}{' '}
            not in the total.
          </span>{' '}
          The cost is unknown when a request is stopped, fails, or uses a model without a saved
          price.
        </p>
      )}

      <CostChart days={days} dollars={dollars} date={date} />

      <h2 className="mt-10 text-[15px] font-semibold">Every day</h2>
      <div className="group-box mt-3 overflow-x-auto" role="region" aria-label="Cost for each day" tabIndex={0}>
        <table className="w-full text-right text-[13px] whitespace-nowrap tabular-nums">
          <thead className="text-muted">
            <tr className="border-b border-line *:h-9 *:px-3 *:font-normal *:first:pl-4 *:last:pr-4">
              <th scope="col" className="text-left">
                Day (UTC)
              </th>
              <th scope="col">Requests</th>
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
                className="border-b border-line *:h-10 *:px-3 *:first:pl-4 *:last:pr-4 last:border-0"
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

      <p className="mt-5 max-w-prose text-[13px] leading-5 text-muted">
        Athena calculates these costs from the tokens that the AI provider reports and its standard
        prices. They are not your bill, and they do not include tax.
      </p>
    </>
  )
}
