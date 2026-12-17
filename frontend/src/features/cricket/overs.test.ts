import { formatOvers, parseOvers } from './overs'

describe('parseOvers', () => {
  it('reads scoreboard notation: the decimal is balls, not tenths', () => {
    expect(parseOvers('12.3')).toBe(75)
    expect(parseOvers('0')).toBe(0)
    expect(parseOvers(' 20 ')).toBe(120)
  })

  it('rejects impossible values', () => {
    for (const bad of ['12.6', '21', '-1', 'abc', '1.23', '']) expect(parseOvers(bad)).toBeNull()
  })

  it('round-trips with formatOvers', () => {
    expect(formatOvers(75)).toBe('12.3')
  })
})
