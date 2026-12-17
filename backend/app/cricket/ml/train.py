"""Train and evaluate the T20 models.

Honest evaluation: the test set is the most recent ~20% of matches by date, never seen in
training (so there is no leakage from the future, and no match is split across sets).
Each model is compared with a simple baseline; the served model is then refitted on all
data with the same settings, and the hold-out figures are reported as its expected accuracy.
"""

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, mean_absolute_error

from app.cricket.ml.features import (
    BALLS,
    CHASE_FEATURES,
    PROJECTION_FEATURES,
    chase_rows,
    projection_rows,
    time_split,
)

MODEL_VERSION = "t20-v1"
# A nominal 85% band (7.5th-92.5th percentile): on the hold-out matches it catches about 80%
# of real totals, because scoring keeps rising and the newest matches score highest.
QUANTILES = {"low": 0.075, "median": 0.5, "high": 0.925}
RECENCY_HALF_LIFE_YEARS = 4
SEED = 0

LIMITATIONS = [
    "Uses only the match state (runs, balls, wickets) and men's/women's cricket: it does not "
    "know the teams, players, venue, pitch or weather.",
    "Trained on 20-over T20 matches without rain interruptions; not applied to other formats.",
    "Historical charts replay matches the model was trained on, so they look more certain "
    "than a live forecast would be. The hold-out figures are the honest accuracy.",
    "A statistical estimate, not a guarantee and not betting advice.",
]


def _projection_model(quantile: float) -> HistGradientBoostingRegressor:
    # Monotonic: more balls used (same runs) -> lower total; more runs -> higher;
    # more wickets -> lower.
    return HistGradientBoostingRegressor(
        loss="quantile",
        quantile=quantile,
        # balls, runs, wickets, female, run_rate, recent_runs, recent_wickets
        monotonic_cst=[-1, 1, -1, 0, 1, 0, 0],
        max_iter=200,
        random_state=SEED,
    )


def _chase_model() -> HistGradientBoostingClassifier:
    # Monotonic: more runs needed -> less likely; more balls or wickets left -> more likely.
    return HistGradientBoostingClassifier(
        monotonic_cst=[-1, 1, 1, 0], max_iter=200, random_state=SEED
    )


def recency_weights(dates: pd.Series) -> np.ndarray:
    """A match's weight halves every RECENCY_HALF_LIFE_YEARS back, so the models keep up
    with how T20 is played now (scores have risen over time)."""
    years = (dates.max() - dates).dt.days.to_numpy() / 365.25
    weights: np.ndarray = np.power(0.5, years / RECENCY_HALF_LIFE_YEARS)
    return weights


def _run_rate_projection(df: pd.DataFrame, fallback: float) -> np.ndarray:
    """Baseline: carry on at the current run rate (the scoreboard's 'projected score')."""
    balls = df["balls"].to_numpy()
    runs = df["runs"].to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        projected = runs + runs / balls * (BALLS - balls)
    return np.where(balls > 0, projected, fallback)


def _calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict[str, float]]:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    out = []
    for b in range(bins):
        mask = idx == b
        if mask.any():
            out.append(
                {
                    "lower": round(float(edges[b]), 2),
                    "upper": round(float(edges[b + 1]), 2),
                    "predicted": round(float(p[mask].mean()), 3),
                    "observed": round(float(y[mask].mean()), 3),
                    "count": int(mask.sum()),
                }
            )
    return out


def _period(df: pd.DataFrame) -> dict[str, Any]:
    return {
        "matches": int(df["match_id"].nunique()),
        "rows": len(df),
        "first": df["start_date"].min().date().isoformat(),
        "last": df["start_date"].max().date().isoformat(),
    }


def evaluate_projection(rows: pd.DataFrame, cutoff: pd.Timestamp) -> dict[str, Any]:
    train, test = rows[rows["start_date"] < cutoff], rows[rows["start_date"] >= cutoff]
    X, y, w = train[PROJECTION_FEATURES], train["final_total"], recency_weights(train["start_date"])
    preds = {
        name: _projection_model(q).fit(X, y, sample_weight=w).predict(test[PROJECTION_FEATURES])
        for name, q in QUANTILES.items()
    }
    actual = test["final_total"].to_numpy()
    baseline = _run_rate_projection(test, float(y.mean()))

    def phase(min_balls: int) -> dict[str, float]:
        m = test["balls"].to_numpy() >= min_balls
        return {
            "model_mae": round(float(mean_absolute_error(actual[m], preds["median"][m])), 1),
            "baseline_mae": round(float(mean_absolute_error(actual[m], baseline[m])), 1),
        }

    inside = (actual >= preds["low"]) & (actual <= preds["high"])
    return {
        "train": _period(train),
        "test": _period(test),
        "mae_runs": round(float(mean_absolute_error(actual, preds["median"])), 1),
        "baseline_mae_runs": round(float(mean_absolute_error(actual, baseline)), 1),
        "baseline": "current run rate continued to 20 overs",
        "by_phase": {
            "after 6 overs": phase(36),
            "after 10 overs": phase(60),
            "after 15 overs": phase(90),
            "after 18 overs": phase(108),
        },
        "range_coverage": round(float(inside.mean()), 3),
        "range_avg_width_runs": round(float((preds["high"] - preds["low"]).mean()), 1),
    }


def evaluate_chase(rows: pd.DataFrame, cutoff: pd.Timestamp) -> dict[str, Any]:
    train, test = rows[rows["start_date"] < cutoff], rows[rows["start_date"] >= cutoff]
    X, y, w = train[CHASE_FEATURES], train["won"], recency_weights(train["start_date"])
    p = _chase_model().fit(X, y, sample_weight=w).predict_proba(test[CHASE_FEATURES])[:, 1]
    base = LogisticRegression(max_iter=1000).fit(X, y).predict_proba(test[CHASE_FEATURES])[:, 1]
    yt = test["won"].to_numpy()
    return {
        "train": _period(train),
        "test": _period(test),
        "log_loss": round(float(log_loss(yt, p)), 4),
        "brier": round(float(brier_score_loss(yt, p)), 4),
        "accuracy": round(float(((p >= 0.5) == yt).mean()), 3),
        "baseline": "logistic regression on the same inputs",
        "baseline_log_loss": round(float(log_loss(yt, base)), 4),
        "baseline_brier": round(float(brier_score_loss(yt, base)), 4),
        "chasing_win_rate": round(float(yt.mean()), 3),
        "calibration": _calibration(yt, p),
    }


def train_all(deliveries: pd.DataFrame) -> tuple[dict[str, Any], dict[str, Any]]:
    """Evaluate on the hold-out period, then refit on everything. Returns (models, card)."""
    proj, chase = projection_rows(deliveries), chase_rows(deliveries)
    cutoff = time_split(deliveries)
    card = {
        "version": MODEL_VERSION,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "test_from": cutoff.date().isoformat(),
        "eligible_matches": int(deliveries["match_id"].nunique()),
        # The served models are refitted on every eligible match up to this date.
        "data_to": deliveries["start_date"].max().date().isoformat(),
        "limitations": LIMITATIONS,
        "projection": {
            "description": "Final first-innings total: a middle estimate and a likely range.",
            "inputs": PROJECTION_FEATURES,
            "algorithm": "gradient-boosted trees, quantile loss (7.5th, 50th, 92.5th "
            "percentile), recent seasons weighted more",
            "metrics": evaluate_projection(proj, cutoff),
        },
        "chase": {
            "description": "Probability that the chasing side wins.",
            "inputs": CHASE_FEATURES,
            "algorithm": "gradient-boosted trees (classifier) with monotonic constraints, "
            "recent seasons weighted more",
            "metrics": evaluate_chase(chase, cutoff),
        },
    }
    models = {
        "projection": {
            name: _projection_model(q).fit(
                proj[PROJECTION_FEATURES],
                proj["final_total"],
                sample_weight=recency_weights(proj["start_date"]),
            )
            for name, q in QUANTILES.items()
        },
        "chase": _chase_model().fit(
            chase[CHASE_FEATURES], chase["won"], sample_weight=recency_weights(chase["start_date"])
        ),
    }
    return models, card
