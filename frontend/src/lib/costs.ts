export type Costs = {
  calls: number
  unknown_calls: number
  input_tokens: number
  cached_tokens: number
  output_tokens: number
  paid_usd: number
  full_price_usd: number
}
export type DayCosts = Costs & { day: string }
export type CostReport = { total: Costs; days: DayCosts[] }

/** The last days until today (UTC), oldest first. Days without answers have no costs. */
export function lastDays(days: DayCosts[], count: number, now = Date.now()) {
  return Array.from({ length: count }, (_, index) => {
    const day = new Date(now - (count - 1 - index) * 86_400_000).toISOString().slice(0, 10)
    return { day, costs: days.find((costs) => costs.day === day) }
  })
}

/** The top of a chart axis: a round number that is not below the highest value. */
export function axisTop(highest: number): number {
  if (highest <= 0) return 0.01
  const power = 10 ** Math.floor(Math.log10(highest))
  const step = [1, 2, 4, 6, 8, 10].find((step) => step * power >= highest * (1 - 1e-9))!
  return Number((step * power).toPrecision(2))
}
