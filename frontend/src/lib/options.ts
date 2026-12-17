import type { Option } from '../components/Select'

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
