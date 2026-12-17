import type { InningsScorecard } from '../api/types'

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

export function inningsTitle(inn: InningsScorecard): string {
  return `${inn.batting_team.name}${inn.is_super_over ? ' · Super over' : ''}`
}

/** A match's format as cricket sites show it: T20 internationals are "T20I". */
export function matchFormat(m: { match_type: string; team_type: string }): string {
  return m.match_type === 'T20' && m.team_type === 'international' ? 'T20I' : m.match_type
}
