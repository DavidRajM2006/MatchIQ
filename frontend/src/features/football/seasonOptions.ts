import type { FootballCompetition } from '../../api/types'
import type { Option } from '../../components/Select'

/** "FIFA World Cup 2022 (64)" options, one per imported competition season. */
export function seasonOptions(competitions: FootballCompetition[] | undefined, allLabel: string): Option[] {
  return [
    { value: '', label: allLabel },
    ...(competitions ?? []).flatMap((c) =>
      c.seasons.map((s) => ({ value: String(s.id), label: `${c.name} ${s.name}` })),
    ),
  ]
}

export function intParam(value: string | null): number | undefined {
  const n = Number(value)
  return Number.isInteger(n) && n > 0 ? n : undefined
}
