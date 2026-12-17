"""Apply the trained models to match states. Pure functions of (models, states).

Finished states are decided by the rules, not the model: a completed first innings is
its own total; a chase is won once the target is reached and lost when the balls or
wickets run out.
"""

import numpy as np
import pandas as pd

from app.cricket.ml.features import (
    BALLS,
    CHASE_FEATURES,
    PROJECTION_FEATURES,
    WICKETS,
    add_projection_inputs,
)
from app.cricket.ml.store import TrainedModels


def project_totals(m: TrainedModels, states: pd.DataFrame) -> pd.DataFrame:
    """Add low / median / high final totals to first-innings states.

    `states` needs balls, runs, wickets, female, recent_runs, recent_wickets.
    """
    out = add_projection_inputs(states)
    x = out[PROJECTION_FEATURES]
    raw = np.sort(
        np.column_stack([m.projection[k].predict(x) for k in ("low", "median", "high")]), axis=1
    )
    runs = out["runs"].to_numpy()[:, None]
    values = np.maximum(np.rint(raw), runs)  # can't finish below the runs already scored
    over = ((out["balls"] >= BALLS) | (out["wickets"] >= WICKETS)).to_numpy()
    values[over] = runs[over]
    out[["low", "median", "high"]] = values.astype(int)
    return out


def chase_probabilities(m: TrainedModels, states: pd.DataFrame) -> np.ndarray:
    """Probability the chasing side wins. `states` needs target, runs, balls, wickets, female."""
    runs_needed = states["target"] - states["runs"]
    balls_left = BALLS - states["balls"]
    wickets_left = WICKETS - states["wickets"]
    x = pd.DataFrame(
        {
            "runs_needed": runs_needed.clip(lower=1),
            "balls_left": balls_left.clip(lower=1),
            "wickets_left": wickets_left.clip(lower=1),
            "female": states["female"],
        }
    )[CHASE_FEATURES]
    p = m.chase.predict_proba(x)[:, 1]
    p = np.where((balls_left <= 0) | (wickets_left <= 0), 0.0, p)
    p = np.where(runs_needed <= 0, 1.0, p)
    result: np.ndarray = np.round(p, 3)
    return result


def run_rate_projection(balls: int, runs: int) -> int | None:
    """What a scoreboard shows: the current run rate carried on to 20 overs."""
    return round(runs + runs / balls * (BALLS - balls)) if balls else None
