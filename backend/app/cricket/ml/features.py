"""Turn ball-by-ball data into training rows.

`load_deliveries` is the only function that touches the database; everything else is
pure pandas so it can be unit-tested on small hand-made frames.

Eligible matches (the model only ever sees, and is only ever applied to, these):
men's or women's T20 scheduled for 20 six-ball overs, no rain rule (D/L) applied,
not abandoned, and a full 20-over target in the chase.
"""

from typing import Any

import pandas as pd
from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.orm import Session

from app.cricket.models import (
    NOT_A_TEAM_WICKET,
    CricketDelivery,
    CricketInnings,
    CricketMatch,
    CricketWicket,
)

BALLS = 120  # 20 overs x 6
WICKETS = 10

RECENT_BALLS = 30  # "last 5 overs"
PROJECTION_FEATURES = [
    "balls",
    "runs",
    "wickets",
    "female",
    "run_rate",
    "recent_runs",
    "recent_wickets",
]
CHASE_FEATURES = ["runs_needed", "balls_left", "wickets_left", "female"]

D, Inn, M, W = CricketDelivery, CricketInnings, CricketMatch, CricketWicket


def eligible_match_conditions() -> list[Any]:
    return [
        M.match_type == "T20",
        M.scheduled_overs == 20,
        M.balls_per_over == 6,
        M.method.is_(None),
        func.coalesce(M.result, "") != "no result",
    ]


def deliveries_query() -> Select[*tuple[Any, ...]]:
    team_wickets = (
        select(W.delivery_id, func.count().label("n"))
        .where(W.kind.not_in(NOT_A_TEAM_WICKET))
        .group_by(W.delivery_id)
        .subquery()
    )
    return (
        select(
            M.id.label("match_id"),
            M.start_date,
            (M.gender == "female").label("female"),
            M.winner_id,
            Inn.number.label("innings"),
            Inn.batting_team_id,
            Inn.target_runs,
            Inn.target_overs,
            D.runs_total.label("r"),
            case((and_(D.extras_wides == 0, D.extras_noballs == 0), 1), else_=0).label("legal"),
            func.coalesce(team_wickets.c.n, 0).label("w"),
        )
        .join(Inn, Inn.id == D.innings_id)
        .join(M, M.id == Inn.match_id)
        .outerjoin(team_wickets, team_wickets.c.delivery_id == D.id)
        .where(*eligible_match_conditions(), Inn.is_super_over.is_(False), Inn.number <= 2)
        .order_by(M.id, Inn.number, D.over_number, D.ball_in_over)
    )


def load_deliveries(db: Session) -> pd.DataFrame:
    rows = db.execute(deliveries_query()).all()
    df = pd.DataFrame(rows, columns=list(deliveries_query().selected_columns.keys()))
    # Compact integer types keep ~2 million rows small in memory.
    df = df.astype(
        {"r": "int16", "legal": "int8", "w": "int8", "innings": "int8", "female": "int8"}
    )
    df["start_date"] = pd.to_datetime(df["start_date"])
    return df


def innings_states(deliveries: pd.DataFrame) -> pd.DataFrame:
    """One row per (match, innings, legal balls bowled): the score after that ball.

    Includes the state before the first ball (0 balls, 0 runs, 0 wickets). When several
    deliveries share a ball count (wides, no-balls) the last one is kept.
    """
    d = deliveries
    keys = ["match_id", "innings"]
    g = d.groupby(keys, sort=False)
    states = d[keys].copy()
    states["balls"] = g["legal"].cumsum()
    states["runs"] = g["r"].cumsum()
    states["wickets"] = g["w"].cumsum()
    states = states.drop_duplicates(subset=[*keys, "balls"], keep="last")
    starts = d[keys].drop_duplicates().assign(balls=0, runs=0, wickets=0)
    out = pd.concat([starts, states]).drop_duplicates(subset=[*keys, "balls"], keep="last")
    return out.sort_values([*keys, "balls"], kind="stable").reset_index(drop=True)


def add_projection_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Derived inputs shared by training and prediction (so they can never disagree).

    Expects balls, runs, wickets, recent_runs and recent_wickets (runs and wickets in the
    previous 30 legal balls, or since the start of the innings if fewer).
    """
    out = df.copy()
    out["run_rate"] = (out["runs"] * 6 / out["balls"].clip(lower=1)).where(out["balls"] > 0, 0.0)
    return out


def with_recent_scoring(states: pd.DataFrame) -> pd.DataFrame:
    """Runs and wickets in the previous RECENT_BALLS legal balls of the same innings."""
    keys = ["match_id", "innings"]
    earlier = states[[*keys, "balls", "runs", "wickets"]].rename(
        columns={"runs": "runs_before", "wickets": "wickets_before"}
    )
    earlier["balls"] += RECENT_BALLS
    out = states.merge(earlier, on=[*keys, "balls"], how="left")
    out["recent_runs"] = out["runs"] - out["runs_before"].fillna(0).astype(int)
    out["recent_wickets"] = out["wickets"] - out["wickets_before"].fillna(0).astype(int)
    return out.drop(columns=["runs_before", "wickets_before"])


def _match_info(deliveries: pd.DataFrame) -> pd.DataFrame:
    cols = ["match_id", "innings", "start_date", "female", "winner_id", "batting_team_id"]
    return deliveries[[*cols, "target_runs", "target_overs"]].drop_duplicates(
        ["match_id", "innings"]
    )


def projection_rows(deliveries: pd.DataFrame) -> pd.DataFrame:
    """First-innings states -> final first-innings total (complete innings only)."""
    states = innings_states(deliveries)
    first = states[states["innings"] == 1]
    final = first.groupby("match_id").agg(
        final_total=("runs", "last"),
        final_balls=("balls", "last"),
        final_wickets=("wickets", "last"),
    )
    # An innings that stopped before 20 overs without being bowled out was interrupted.
    complete = final[(final["final_balls"] == BALLS) | (final["final_wickets"] >= WICKETS)]
    rows = with_recent_scoring(first).join(complete["final_total"], on="match_id", how="inner")
    rows = rows[(rows["balls"] < BALLS) & (rows["wickets"] < WICKETS)]
    info = _match_info(deliveries)
    info = info[info["innings"] == 1][["match_id", "start_date", "female"]]
    return add_projection_inputs(rows.merge(info, on="match_id")).reset_index(drop=True)


def chase_rows(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Second-innings states -> did the chasing side win? (ties and no-winner excluded)."""
    states = innings_states(deliveries)
    info = _match_info(deliveries)
    second_info = info[
        (info["innings"] == 2)
        & info["winner_id"].notna()
        & info["target_runs"].notna()
        & (info["target_overs"].isna() | (info["target_overs"] == 20))
    ]
    rows = states[states["innings"] == 2].merge(
        second_info[
            ["match_id", "start_date", "female", "winner_id", "batting_team_id", "target_runs"]
        ],
        on="match_id",
    )
    rows["runs_needed"] = rows["target_runs"].astype(int) - rows["runs"]
    rows["balls_left"] = BALLS - rows["balls"]
    rows["wickets_left"] = WICKETS - rows["wickets"]
    rows["won"] = (rows["winner_id"] == rows["batting_team_id"]).astype("int8")
    # Finished states (target reached, out of balls or wickets) are decided by the rules.
    live = (rows["runs_needed"] > 0) & (rows["balls_left"] > 0) & (rows["wickets_left"] > 0)
    keep = ["match_id", "start_date", "female", "won", "runs", "balls", "wickets"]
    return rows.loc[live, keep + ["runs_needed", "balls_left", "wickets_left"]].reset_index(
        drop=True
    )


def time_split(matches: pd.DataFrame, test_share: float = 0.2) -> pd.Timestamp:
    """Cut-off date: matches on/after it form the test set (the most recent ~test_share)."""
    dates = matches.drop_duplicates("match_id")["start_date"].sort_values()
    cutoff: pd.Timestamp = pd.Timestamp(dates.iloc[int(len(dates) * (1 - test_share))])
    return cutoff
