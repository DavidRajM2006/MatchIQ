/**
 * Parse overs as written on a scoreboard: "12.3" means 12 overs and 3 balls (= 75 balls),
 * not 12.3 overs. Returns the number of balls, or null if the text isn't valid.
 */
export function parseOvers(text: string, maxOvers = 20, ballsPerOver = 6): number | null {
  const m = /^\s*(\d{1,2})(?:\.(\d))?\s*$/.exec(text)
  if (!m) return null
  const overs = Number(m[1])
  const balls = m[2] === undefined ? 0 : Number(m[2])
  if (balls >= ballsPerOver) return null
  const total = overs * ballsPerOver + balls
  return total <= maxOvers * ballsPerOver ? total : null
}

export function formatOvers(balls: number, ballsPerOver = 6): string {
  return `${Math.floor(balls / ballsPerOver)}.${balls % ballsPerOver}`
}
