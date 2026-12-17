// Chart colours from the validated reference palette (categorical slots in FIXED order:
// innings 1 is always slot 1, innings 2 slot 2, ...). Never cycle or generate hues.
// Slots 2-4 are below 3:1 contrast on white, so every chart also has direct labels or a
// table view (ChartPanel's Table toggle).
export const SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600'] as const

export const AXIS = {
  tick: { fill: '#64748b', fontSize: 12 }, // slate-500: recessive axis text
  line: '#cbd5e1', // slate-300
  grid: '#e2e8f0', // slate-200
}

export const TEXT_PRIMARY = '#0f172a' // slate-900
export const SURFACE = '#ffffff'

export function seriesColor(index: number): string {
  return SERIES[Math.min(index, SERIES.length - 1)]
}
