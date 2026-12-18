const dateFmt = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})

/** "2024-05-26" -> "26 May 2024". Dates are calendar days, so format in UTC to avoid shifts. */
export function formatDate(iso: string): string {
  return dateFmt.format(new Date(`${iso}T00:00:00Z`))
}

export function formatDateRange(start: string, end: string): string {
  return start === end ? formatDate(start) : `${formatDate(start)} – ${formatDate(end)}`
}

export function formatNumber(n: number | null | undefined, digits = 2): string {
  return n === null || n === undefined ? '–' : n.toFixed(digits)
}

export const GENDER_LABEL: Record<string, string> = { male: "Men's", female: "Women's" }

const timeFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

/** A moment in the visitor's own time zone: "18 Dec, 20:00". */
export function formatLocalTime(iso: string): string {
  return timeFmt.format(new Date(iso))
}

/** "just now", "12 minutes ago", "3 hours ago". */
export function formatAge(iso: string, now: number = Date.now()): string {
  const minutes = Math.floor((now - new Date(iso).getTime()) / 60_000)
  if (minutes < 1) return 'just now'
  const [n, unit] = minutes < 60 ? [minutes, 'minute'] : [Math.floor(minutes / 60), 'hour']
  return `${n} ${unit}${n === 1 ? '' : 's'} ago`
}
