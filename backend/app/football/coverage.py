"""Is a season complete in StatsBomb's data, or only some of its matches?

StatsBomb's open data mixes whole competitions with selections: one club's matches
(Barcelona across Messi's career, Arsenal 2003/04), or a single final. Tables and
totals for a partial season would mislead, so every season page says which it is.

Rules, from the matches present:
- every match involves the same team (and there are 3+ matches): that team's matches only
- a "Regular Season" stage: complete when all T x (T-1) fixtures of a double round robin
  are present (T = teams)
- a tournament: complete with a group stage, a final and at least 24 matches
- anything else: selected matches only
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

REGULAR_SEASON = "Regular Season"


@dataclass(frozen=True)
class Coverage:
    complete: bool
    note: str | None = None


def season_coverage(
    matches: Sequence[tuple[int, int, str | None]], team_names: dict[int, str]
) -> Coverage:
    """matches: (home team id, away team id, stage) for every match of the season."""
    n = len(matches)
    if n == 0:
        return Coverage(False, "No matches.")
    appearances: Counter[int] = Counter()
    for home, away, _ in matches:
        appearances[home] += 1
        appearances[away] += 1
    team, most = appearances.most_common(1)[0]
    if n >= 3 and most == n and len(appearances) > 2:
        name = team_names.get(team, "one team")
        return Coverage(False, f"Only {name}'s matches are in StatsBomb's open data ({n} matches).")

    regular = [(h, a) for h, a, stage in matches if (stage or "").strip() == REGULAR_SEASON]
    if regular:
        teams = {t for pair in regular for t in pair}
        expected = len(teams) * (len(teams) - 1)
        if len(regular) < expected:
            return Coverage(
                False,
                f"{len(regular)} of the {expected} league fixtures are in StatsBomb's open data.",
            )
        return Coverage(True)

    stages = {(stage or "").strip().lower() for _, _, stage in matches}
    if any("group" in s for s in stages) and "final" in stages and n >= 24:
        return Coverage(True)
    plural = "match is" if n == 1 else "matches are"
    return Coverage(False, f"Only {n} selected {plural} in StatsBomb's open data.")
