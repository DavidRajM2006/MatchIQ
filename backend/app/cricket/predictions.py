"""Prediction endpoints' service layer: calculators, model card, and per-match replays."""

from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.cricket import repository as repo
from app.cricket.ml import features, predict, store
from app.cricket.models import CricketMatch
from app.cricket.schemas import (
    ChasePoint,
    ChaseResult,
    MatchPredictions,
    ModelCard,
    ProjectionPoint,
    ProjectionResult,
    TeamRef,
)


def models() -> store.TrainedModels:
    return store.load(get_settings().model_dir)


def model_card() -> ModelCard:
    return ModelCard.model_validate(models().card)


def project(
    female: bool, balls: int, runs: int, wickets: int, recent_runs: int, recent_wickets: int
) -> ProjectionResult:
    m = models()
    state = pd.DataFrame(
        [
            {
                "balls": balls,
                "runs": runs,
                "wickets": wickets,
                "female": int(female),
                "recent_runs": recent_runs,
                "recent_wickets": recent_wickets,
            }
        ]
    )
    row = predict.project_totals(m, state).to_dict("records")[0]
    return ProjectionResult(
        low=int(row["low"]),
        median=int(row["median"]),
        high=int(row["high"]),
        run_rate_projection=predict.run_rate_projection(balls, runs),
        model_version=m.card["version"],
    )


def chase(female: bool, target: int, runs: int, balls: int, wickets: int) -> ChaseResult:
    m = models()
    state = pd.DataFrame(
        [
            {
                "target": target,
                "runs": runs,
                "balls": balls,
                "wickets": wickets,
                "female": int(female),
            }
        ]
    )
    balls_left = features.BALLS - balls
    runs_needed = max(target - runs, 0)
    return ChaseResult(
        win_probability=float(predict.chase_probabilities(m, state)[0]),
        runs_needed=runs_needed,
        balls_left=balls_left,
        required_run_rate=round(runs_needed * 6 / balls_left, 2) if balls_left else None,
        model_version=m.card["version"],
    )


def _not_eligible(match_id: int, reason: str) -> MatchPredictions:
    return MatchPredictions(
        match_id=match_id,
        eligible=False,
        reason=reason,
        model_version=None,
        in_training_data=False,
        first_innings_team=None,
        chasing_team=None,
        first_innings_total=None,
        target=None,
        first_innings=[],
        chase=[],
    )


def _over_ends(states: pd.DataFrame) -> pd.DataFrame:
    """The state at the end of every over, plus the start and the final state."""
    last = states["balls"] == states["balls"].max()
    ends: pd.DataFrame = states[(states["balls"] % 6 == 0) | last]
    return ends.drop_duplicates("balls", keep="last")


def match_predictions(db: Session, match_id: int) -> MatchPredictions:
    m = repo.get_match(db, match_id)
    if m is None:
        raise NotFoundError(f"Cricket match {match_id} not found")
    eligible = db.scalar(
        select(CricketMatch.id).where(
            CricketMatch.id == match_id, *features.eligible_match_conditions()
        )
    )
    if eligible is None:
        return _not_eligible(
            match_id,
            "Predictions cover 20-over T20 matches without rain interruptions (no D/L) "
            "that produced a result.",
        )
    deliveries = pd.DataFrame(
        db.execute(features.deliveries_query().where(CricketMatch.id == match_id)).all(),
        columns=list(features.deliveries_query().selected_columns.keys()),
    )
    if deliveries.empty:
        return _not_eligible(match_id, "No ball-by-ball data recorded for this match.")

    trained = models()
    female = int(m.gender == "female")
    states = features.with_recent_scoring(features.innings_states(deliveries))
    states["female"] = female
    innings = {i.number: i for i in repo.innings_for_match(db, match_id) if not i.is_super_over}
    teams = {
        t.id: TeamRef(id=t.id, name=t.name)
        for t in repo.teams_by_id(db, {m.team1_id, m.team2_id}).values()
    }

    first = _over_ends(states[states["innings"] == 1])
    projected = predict.project_totals(trained, first)
    first_points = [
        ProjectionPoint(
            over=int(r["balls"]) // 6,
            balls=int(r["balls"]),
            runs=int(r["runs"]),
            wickets=int(r["wickets"]),
            low=int(r["low"]),
            median=int(r["median"]),
            high=int(r["high"]),
        )
        for r in projected.to_dict("records")
    ]

    chase_points: list[ChasePoint] = []
    target = None
    second = innings.get(2)
    if second is not None and (second.target_overs in (None, 20)):
        target = second.target_runs
        rows = _over_ends(states[states["innings"] == 2])
        if target is not None and not rows.empty:
            rows = rows.assign(target=target)
            probs = predict.chase_probabilities(trained, rows)
            chase_points = [
                ChasePoint(
                    over=int(r["balls"]) // 6,
                    balls=int(r["balls"]),
                    runs=int(r["runs"]),
                    wickets=int(r["wickets"]),
                    win_probability=float(p),
                )
                for r, p in zip(rows.to_dict("records"), probs, strict=True)
            ]

    first_inn = innings.get(1)
    return MatchPredictions(
        match_id=match_id,
        eligible=True,
        reason=None,
        model_version=trained.card["version"],
        in_training_data=m.start_date <= date.fromisoformat(trained.card["data_to"]),
        first_innings_team=teams.get(first_inn.batting_team_id) if first_inn else None,
        chasing_team=teams.get(second.batting_team_id) if second else None,
        first_innings_total=first_points[-1].runs if first_points else None,
        target=target,
        first_innings=first_points,
        chase=chase_points,
    )
