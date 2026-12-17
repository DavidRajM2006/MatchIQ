// Football match clock helpers. StatsBomb's `minute` is elapsed minutes on the match clock
// (10:00-10:59 -> minute 10), which broadcasters show as the 11th minute ("11'").

/** Scheduled end of each period on the match clock (1st half, 2nd half, extra time). */
const PERIOD_END: Record<number, number> = { 1: 45, 2: 90, 3: 105, 4: 120 }

/** Broadcast-style minute: "11'", or "45+2'" in stoppage time. */
export function displayMinute(period: number, minute: number): string {
  const end = PERIOD_END[period]
  if (end !== undefined && minute >= end) return `${end}+${minute - end + 1}'`
  return `${minute + 1}'`
}

/**
 * A time for plotting on one continuous axis. Stoppage time is drawn at the end of its
 * period, because the next period's clock restarts at the scheduled minute (2nd half at 45:00).
 */
export function plotMinute(period: number, minute: number, second: number): number {
  const t = minute + second / 60
  const end = PERIOD_END[period]
  return end !== undefined ? Math.min(t, end) : t
}

export const PERIOD_NAME: Record<number, string> = {
  1: '1st half',
  2: '2nd half',
  3: 'Extra time, 1st half',
  4: 'Extra time, 2nd half',
  5: 'Penalty shoot-out',
}
