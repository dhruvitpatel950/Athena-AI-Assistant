import { axisTop, type DayCosts, lastDays } from '../../lib/costs'

type Props = { days: DayCosts[]; dollars: Intl.NumberFormat; date: Intl.DateTimeFormat }

const DAYS = 30

/** A bar for the money paid each day, and a mark at the price without caching. */
export default function CostChart({ days, dollars, date }: Props) {
  const shown = lastDays(days, DAYS)
  const top = axisTop(
    Math.max(...shown.map(({ costs }) => Math.max(costs?.paid_usd ?? 0, costs?.full_price_usd ?? 0))),
  )
  const height = (value: number) => `${(value / top) * 100}%`
  const label = (day: string) => date.format(new Date(day))

  return (
    <figure className="mt-10">
      <figcaption className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <h2 className="font-display font-medium">Last {DAYS} days</h2>
        <div className="flex gap-5 text-sm text-soft">
          <span className="flex items-center gap-2">
            <span className="h-3 w-2 rounded-t-sm bg-primary" />
            You paid
          </span>
          <span className="flex items-center gap-2">
            <span className="h-0.5 w-3 bg-soft" />
            Full price
          </span>
        </div>
      </figcaption>

      {/* The table below has the same numbers for screen readers. */}
      <div aria-hidden="true" className="mt-6">
        <div className="relative h-60 md:h-72">
          {[top, top / 2, 0].map((value) => (
            <div
              key={value}
              className="absolute inset-x-0 border-t border-line text-xs text-muted tabular-nums"
              style={{ bottom: height(value) }}
            >
              {value > 0 && <span className="absolute top-1">{dollars.format(value)}</span>}
            </div>
          ))}
          <div className="absolute inset-0 left-20 flex">
            {shown.map(({ day, costs }, index) => (
              <div key={day} className="group relative flex-1 hover:bg-panel/60">
                {costs && (
                  <>
                    <div
                      className="absolute bottom-0 left-1/2 w-3/5 max-w-4 -translate-x-1/2 rounded-t-sm bg-primary"
                      style={{ height: height(costs.paid_usd) }}
                    />
                    <div
                      className="absolute left-1/2 h-0.5 w-4/5 max-w-6 -translate-x-1/2 translate-y-1/2 bg-soft"
                      style={{ bottom: height(costs.full_price_usd) }}
                    />
                  </>
                )}
                <div
                  className={`pointer-events-none absolute top-0 z-10 hidden rounded-lg border border-line bg-surface px-3 py-2 text-xs leading-5 whitespace-nowrap text-soft tabular-nums group-hover:block ${index < DAYS / 2 ? 'left-full ml-1' : 'right-full mr-1'}`}
                >
                  <p className="font-medium text-ink">{label(day)}</p>
                  {costs ? (
                    <>
                      <p>You paid {dollars.format(costs.paid_usd)}</p>
                      <p>Full price {dollars.format(costs.full_price_usd)}</p>
                    </>
                  ) : (
                    <p>No answers</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="mt-2 ml-20 flex justify-between text-xs text-muted">
          <span>{label(shown[0].day)}</span>
          <span>Today</span>
        </div>
      </div>
    </figure>
  )
}
