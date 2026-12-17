import { displayMinute, plotMinute } from './football'

describe('football clock', () => {
  it('shows broadcast minutes, with stoppage time as 45+n', () => {
    expect(displayMinute(1, 10)).toBe("11'")
    expect(displayMinute(1, 45)).toBe("45+1'")
    expect(displayMinute(1, 47)).toBe("45+3'")
    expect(displayMinute(2, 45)).toBe("46'")
    expect(displayMinute(2, 93)).toBe("90+4'")
  })

  it('keeps the timeline in order across stoppage time', () => {
    expect(plotMinute(1, 47, 30)).toBe(45) // first-half stoppage drawn at 45
    expect(plotMinute(2, 45, 30)).toBe(45.5)
    expect(plotMinute(1, 10, 30)).toBe(10.5)
  })
})
