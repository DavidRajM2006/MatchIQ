"""SIMULATED T20 matches for testing the prediction pipeline. Not real cricket data.

Each ball is drawn at random; the chase winner follows from the simulated runs, so the
models have a genuine (if simple) pattern to learn.
"""

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

from tests.cricket_factory import d

RUNS = np.array([0, 1, 2, 4, 6])


def _innings(
    rng: np.random.Generator, female: int, target: int | None
) -> list[tuple[int, int, int]]:
    """List of (runs, legal, wicket) deliveries."""
    p = (
        np.array([0.38, 0.37, 0.09, 0.11, 0.05])
        if not female
        else np.array([0.45, 0.36, 0.08, 0.09, 0.02])
    )
    balls = runs = wkts = 0
    out = []
    while balls < 120 and wkts < 10 and (target is None or runs < target):
        if rng.random() < 0.03:  # wide
            out.append((1, 0, 0))
            runs += 1
            continue
        w = int(rng.random() < 0.05)
        r = 0 if w else int(rng.choice(RUNS, p=p))
        out.append((r, 1, w))
        balls, runs, wkts = balls + 1, runs + r, wkts + w
    return out


def simulated_deliveries(n_matches: int = 300, seed: int = 0) -> pd.DataFrame:
    """Rows shaped like app.cricket.ml.features.load_deliveries()."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []
    for match_id in range(1, n_matches + 1):
        female = int(rng.random() < 0.3)
        start = pd.Timestamp(date(2010, 1, 1) + timedelta(days=int(rng.integers(0, 3650))))
        first = _innings(rng, female, None)
        target = sum(r for r, _, _ in first) + 1
        second = _innings(rng, female, target)
        chased = sum(r for r, _, _ in second)
        winner = 2 if chased >= target else (None if chased == target - 1 else 1)
        for number, (team, balls, tgt) in enumerate(
            [(1, first, None), (2, second, target)], start=1
        ):
            for r, legal, w in balls:
                rows.append(
                    {
                        "match_id": match_id,
                        "start_date": start,
                        "female": female,
                        "winner_id": winner,
                        "innings": number,
                        "batting_team_id": team,
                        "target_runs": tgt,
                        "target_overs": 20.0 if tgt else None,
                        "r": r,
                        "legal": legal,
                        "w": w,
                    }
                )
    return pd.DataFrame(rows)


def twenty_over_match() -> dict[str, Any]:
    """A Cricsheet-format 20-over T20: Alpha make 120/0 (a single off every ball);
    Beta chase 121 with a two off every ball, winning off the 61st ball."""
    alpha = [f"A{i}" for i in range(1, 12)]
    beta = [f"B{i}" for i in range(1, 12)]
    first = [
        {"over": o, "deliveries": [d("A1", "A2", "B1", 1) for _ in range(6)]} for o in range(20)
    ]
    second_balls = [d("B1", "B2", "A1", 2) for _ in range(61)]
    second = [{"over": i // 6, "deliveries": second_balls[i : i + 6]} for i in range(0, 61, 6)]
    return {
        "meta": {"data_version": "1.3.0", "created": "2026-01-01", "revision": 1},
        "info": {
            "balls_per_over": 6,
            "dates": ["2026-03-01"],
            "gender": "male",
            "match_type": "T20",
            "overs": 20,
            "players": {"Alpha XI": alpha, "Beta XI": beta},
            "registry": {"people": {p: f"id{p.lower():0>6}" for p in alpha + beta}},
            "season": "2026",
            "team_type": "club",
            "teams": ["Alpha XI", "Beta XI"],
            "toss": {"winner": "Alpha XI", "decision": "bat"},
            "outcome": {"winner": "Beta XI", "by": {"wickets": 10}},
        },
        "innings": [
            {"team": "Alpha XI", "overs": first},
            {"team": "Beta XI", "target": {"runs": 121, "overs": 20}, "overs": second},
        ],
    }
