import type { InningsScorecard } from '../../api/types'
import type { Option } from '../../components/Select'

// T20I = T20 internationals; T20 = every T20 match, internationals and leagues (IPL...) together.
export const FORMATS = ['Test', 'ODI', 'T20I', 'T20'] as const

const FORMAT_LABELS: Record<string, string> = {
  T20I: 'T20I (internationals)',
  T20: 'T20 (all, incl. leagues)',
}

export function formatLabel(f: string): string {
  return FORMAT_LABELS[f] ?? f
}

export function sortFormats(formats: string[]): string[] {
  const order = (f: string) => {
    const i = (FORMATS as readonly string[]).indexOf(f)
    return i === -1 ? FORMATS.length : i
  }
  return [...formats].sort((x, y) => order(x) - order(y) || x.localeCompare(y))
}

export const FORMAT_OPTIONS: Option[] = [
  { value: '', label: 'All formats' },
  ...FORMATS.map((f) => ({ value: f, label: formatLabel(f) })),
]

export const GENDER_OPTIONS: Option[] = [
  { value: '', label: "Men's & women's" },
  { value: 'male', label: "Men's" },
  { value: 'female', label: "Women's" },
]

/** Compact label for table cells: "All T20s" makes clear the row includes T20Is too. */
export function shortFormatLabel(f: string): string {
  return f === 'T20' ? 'All T20s' : f
}

export function inningsTitle(inn: InningsScorecard): string {
  return `${inn.batting_team.name}${inn.is_super_over ? ' · Super over' : ''}`
}

/** A match's format as cricket sites show it: T20 internationals are "T20I". */
export function matchFormat(m: { match_type: string; team_type: string }): string {
  return m.match_type === 'T20' && m.team_type === 'international' ? 'T20I' : m.match_type
}
