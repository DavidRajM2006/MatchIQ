"""A small SYNTHETIC Cricsheet-format match for tests. Teams and players are invented.

Designed so every scorecard number can be worked out by hand (see test_cricket_api.py):

Innings 1, Alpha XI (balls_per_over = 6)
  Over 0, bowler B3:  A1 four | wide | A1 dot | A1 leg-bye | A2 c B1 b B3 |
                      A3 six off a no-ball | A3 dot | A3 single + A1 run out (B2)
  Over 1, bowler B4:  A4 dot x3 | A4 all-run four | 2 byes | A4 retired hurt
  Over 2, bowler B3:  A5 six dots (a maiden)
Innings 2, Beta XI chases 21: over 0, bowler A1: B1 6, 6, 6, 4  -> 22/0
"""

import copy
from typing import Any

ALPHA = [f"A{i}" for i in range(1, 7)]
BETA = [f"B{i}" for i in range(1, 7)]


def d(
    batter: str,
    non_striker: str,
    bowler: str,
    bat: int = 0,
    *,
    wides: int = 0,
    noballs: int = 0,
    byes: int = 0,
    legbyes: int = 0,
    non_boundary: bool = False,
    wicket: dict[str, Any] | None = None,
) -> dict[str, Any]:
    extras = {
        k: v
        for k, v in {"wides": wides, "noballs": noballs, "byes": byes, "legbyes": legbyes}.items()
        if v
    }
    ext = sum(extras.values())
    out: dict[str, Any] = {
        "batter": batter,
        "bowler": bowler,
        "non_striker": non_striker,
        "runs": {"batter": bat, "extras": ext, "total": bat + ext},
    }
    if non_boundary:
        out["runs"]["non_boundary"] = True
    if extras:
        out["extras"] = extras
    if wicket:
        out["wickets"] = [wicket]
    return out


_MATCH: dict[str, Any] = {
    "meta": {"data_version": "1.3.0", "created": "2026-01-01", "revision": 1},
    "info": {
        "balls_per_over": 6,
        "city": "Testville",
        "dates": ["2026-01-02"],
        "event": {"name": "Synthetic Test Cup", "match_number": 1},
        "gender": "male",
        "match_type": "T20",
        "overs": 3,
        "players": {"Alpha XI": ALPHA, "Beta XI": BETA},
        "registry": {
            "people": {p: f"id{p.lower():0>6}" for p in ALPHA + BETA},
            "venues": {"Synthetic Oval": "venue001"},
        },
        "season": "2026",
        "team_type": "club",
        "teams": ["Alpha XI", "Beta XI"],
        "toss": {"winner": "Alpha XI", "decision": "bat"},
        "venue": "Synthetic Oval",
        "outcome": {"winner": "Beta XI", "by": {"wickets": 10}},
    },
    "innings": [
        {
            "team": "Alpha XI",
            "overs": [
                {
                    "over": 0,
                    "deliveries": [
                        d("A1", "A2", "B3", 4),
                        d("A1", "A2", "B3", wides=1),
                        d("A1", "A2", "B3"),
                        d("A1", "A2", "B3", legbyes=1),
                        d(
                            "A2",
                            "A1",
                            "B3",
                            wicket={
                                "player_out": "A2",
                                "kind": "caught",
                                "fielders": [{"name": "B1"}],
                            },
                        ),
                        d("A3", "A1", "B3", 6, noballs=1),
                        d("A3", "A1", "B3"),
                        d(
                            "A3",
                            "A1",
                            "B3",
                            1,
                            wicket={
                                "player_out": "A1",
                                "kind": "run out",
                                "fielders": [{"name": "B2"}],
                            },
                        ),
                    ],
                },
                {
                    "over": 1,
                    "deliveries": [
                        d("A4", "A3", "B4"),
                        d("A4", "A3", "B4"),
                        d("A4", "A3", "B4"),
                        d("A4", "A3", "B4", 4, non_boundary=True),
                        d("A4", "A3", "B4", byes=2),
                        d(
                            "A4",
                            "A3",
                            "B4",
                            wicket={"player_out": "A4", "kind": "retired hurt"},
                        ),
                    ],
                },
                {"over": 2, "deliveries": [d("A5", "A3", "B3") for _ in range(6)]},
            ],
        },
        {
            "team": "Beta XI",
            "target": {"runs": 21, "overs": 3},
            "overs": [
                {
                    "over": 0,
                    "deliveries": [
                        d("B1", "B2", "A1", 6),
                        d("B1", "B2", "A1", 6),
                        d("B1", "B2", "A1", 6),
                        d("B1", "B2", "A1", 4),
                    ],
                }
            ],
        },
    ],
}


def synthetic_match(**meta_overrides: Any) -> dict[str, Any]:
    """A fresh deep copy, so tests can mutate it freely."""
    m = copy.deepcopy(_MATCH)
    m["meta"].update(meta_overrides)
    return m
