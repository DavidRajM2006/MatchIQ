"""Prediction pipeline: features, honest evaluation, storage, and the API.

Training uses SIMULATED matches (tests/ml_factory.py), never real data, so these tests check
the plumbing and the rules, not cricket accuracy (that is measured on real data by
`python -m app.cricket.ml` and published in the model card).
"""

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import sklearn
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.cricket.ingest.loader import Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from app.cricket.ml import features, predict, store, train
from app.cricket.schemas import ModelCard
from tests.cricket_factory import synthetic_match
from tests.ml_factory import simulated_deliveries, twenty_over_match

API = "/api/v1/cricket"


def _deliveries(balls: list[tuple[int, int, int]], **info: Any) -> pd.DataFrame:
    base: dict[str, Any] = {
        "match_id": 1,
        "innings": 1,
        "start_date": pd.Timestamp("2020-01-01"),
        "female": 0,
    }
    base |= {"winner_id": 1, "batting_team_id": 1, "target_runs": None, "target_overs": None}
    base |= info
    return pd.DataFrame([{**base, "r": r, "legal": legal, "w": w} for r, legal, w in balls])


# --------------------------------------------------------------------------- features


def test_innings_states_count_legal_balls_and_team_wickets() -> None:
    # four, wide, dot + wicket, no-ball single (not legal), single
    d = _deliveries([(4, 1, 0), (1, 0, 0), (0, 1, 1), (2, 0, 0), (1, 1, 0)])
    states = features.innings_states(d)
    assert states[["balls", "runs", "wickets"]].values.tolist() == [
        [0, 0, 0],
        [1, 5, 0],  # after ball 1 = before ball 2, so the wide that followed is included
        [2, 7, 1],  # the no-ball (2 runs) came before ball 3: runs count, the ball doesn't
        [3, 8, 1],
    ]


def test_recent_scoring_looks_back_five_overs() -> None:
    balls = [(1, 1, 1 if i == 2 else 0) for i in range(36)]  # a single a ball; wicket on ball 3
    states = features.with_recent_scoring(features.innings_states(_deliveries(balls)))
    at = states.set_index("balls")
    assert (at.loc[10, "recent_runs"], at.loc[10, "recent_wickets"]) == (10, 1)  # whole innings
    assert (at.loc[36, "recent_runs"], at.loc[36, "recent_wickets"]) == (30, 0)  # balls 7-36


def test_projection_rows_skip_interrupted_innings_and_finished_states() -> None:
    complete = _deliveries([(1, 1, 0)] * 120, match_id=1)
    interrupted = _deliveries([(1, 1, 0)] * 50, match_id=2)  # stopped early, not all out
    rows = features.projection_rows(pd.concat([complete, interrupted]))
    assert set(rows["match_id"]) == {1}
    assert rows["balls"].max() == 119 and (rows["final_total"] == 120).all()
    assert rows.loc[rows["balls"] == 60, "run_rate"].item() == 6.0


def test_chase_rows_label_and_exclusions() -> None:
    first = _deliveries([(1, 1, 0)] * 120, match_id=1, winner_id=2)
    second = _deliveries(
        [(2, 1, 0)] * 61,
        match_id=1,
        innings=2,
        winner_id=2,
        batting_team_id=2,
        target_runs=121,
        target_overs=20.0,
    )
    tie = _deliveries(
        [(1, 1, 0)] * 10, match_id=2, innings=2, winner_id=None, target_runs=11, target_overs=20.0
    )
    short = _deliveries([(1, 1, 0)] * 10, match_id=3, innings=2, target_runs=11, target_overs=12.0)
    rows = features.chase_rows(pd.concat([first, second, tie, short]))
    assert set(rows["match_id"]) == {1}  # ties and shortened chases are left out
    assert (rows["won"] == 1).all()
    assert rows["runs_needed"].min() > 0  # the winning state is decided by the rules
    assert rows.iloc[0][["runs_needed", "balls_left", "wickets_left"]].tolist() == [121, 120, 10]


def test_time_split_keeps_each_match_on_one_side() -> None:
    d = simulated_deliveries(100, seed=1)
    cutoff = features.time_split(d)
    by_match = d.drop_duplicates("match_id")
    test_share = (by_match["start_date"] >= cutoff).mean()
    assert 0.15 <= test_share <= 0.25
    for rows in (features.projection_rows(d), features.chase_rows(d)):
        sides = rows.assign(test=rows["start_date"] >= cutoff).groupby("match_id")["test"].nunique()
        assert (sides == 1).all()


# --------------------------------------------------------------------------- training


@pytest.fixture(scope="module")
def trained_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("models")
    models, card = train.train_all(simulated_deliveries(300))
    store.save(models, card, directory)
    return directory


def test_model_card_is_complete(trained_dir: Path) -> None:
    card = ModelCard.model_validate_json(
        (trained_dir / store.CARD_FILE).read_text(encoding="utf-8")
    )
    assert card.version == train.MODEL_VERSION
    assert card.projection.metrics.test.first >= card.test_from > card.projection.metrics.train.last
    assert 0 <= card.projection.metrics.range_coverage <= 1
    assert card.chase.metrics.calibration and card.limitations


def test_predictions_follow_cricket_logic(trained_dir: Path) -> None:
    m = store.load(trained_dir)
    states = pd.DataFrame(
        {
            "target": [160, 160, 160, 160],
            "runs": [100, 120, 100, 100],
            "balls": [90, 90, 90, 90],
            "wickets": [3, 3, 8, 3],
            "female": [0, 0, 0, 0],
        }
    )
    p = predict.chase_probabilities(m, states)
    assert p[1] >= p[0] >= p[2]  # more runs scored helps; more wickets lost hurts
    # Finished chases are decided by the rules, whatever the model says.
    finished = pd.DataFrame(
        {
            "target": [160, 160, 160],
            "runs": [160, 100, 100],  # target reached | out of balls | all out
            "balls": [90, 120, 90],
            "wickets": [3, 3, 10],
            "female": [0, 0, 0],
        }
    )
    assert predict.chase_probabilities(m, finished).tolist() == [1.0, 0.0, 0.0]


def test_projection_range_is_ordered_and_never_below_current_score(trained_dir: Path) -> None:
    m = store.load(trained_dir)
    states = pd.DataFrame(
        {
            "balls": [0, 60, 119, 120],
            "runs": [0, 80, 190, 200],
            "wickets": [0, 2, 9, 4],
            "female": [0, 0, 1, 0],
            "recent_runs": [0, 40, 60, 50],
            "recent_wickets": [0, 1, 3, 0],
        }
    )
    out = predict.project_totals(m, states)
    assert (out["low"] <= out["median"]).all() and (out["median"] <= out["high"]).all()
    assert (out["low"] >= out["runs"]).all()
    assert out.iloc[3][["low", "median", "high"]].tolist() == [200, 200, 200]  # innings over


def test_missing_or_incompatible_models_are_refused(tmp_path: Path, trained_dir: Path) -> None:
    with pytest.raises(store.ModelUnavailableError):
        store.load(tmp_path)
    for name in (store.MODEL_FILE, store.CARD_FILE):
        (tmp_path / name).write_bytes((trained_dir / name).read_bytes())
    card = json.loads((tmp_path / store.CARD_FILE).read_text(encoding="utf-8"))
    card["sklearn_version"] = "0.0.1"
    (tmp_path / store.CARD_FILE).write_text(json.dumps(card), encoding="utf-8")
    with pytest.raises(store.ModelUnavailableError, match="different scikit-learn"):
        store.load(tmp_path)
    assert sklearn.__version__ != "0.0.1"


# --------------------------------------------------------------------------- API


@pytest.fixture
def with_models(trained_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "model_dir", trained_dir)


def _load(db: Session, raw: dict[str, Any], external_id: str) -> None:
    load_match(
        db, Resolver(db, get_or_create_source(db)), external_id, MatchFile.model_validate(raw)
    )
    db.commit()


def test_api_returns_503_without_models(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "model_dir", tmp_path)
    resp = client.get(f"{API}/predictions/model")
    assert resp.status_code == 503
    assert "python -m app.cricket.ml" in resp.json()["detail"]


@pytest.mark.usefixtures("with_models")
def test_first_innings_calculator(client: TestClient) -> None:
    ok = client.get(
        f"{API}/predictions/first-innings",
        params={"balls": 60, "runs": 80, "wickets": 2, "recent_runs": 40, "recent_wickets": 1},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert 80 <= body["low"] <= body["median"] <= body["high"]
    assert body["run_rate_projection"] == 160 and body["model_version"] == train.MODEL_VERSION
    # In the first 5 overs the "recent" figures are the innings itself, so they're optional.
    assert (
        client.get(
            f"{API}/predictions/first-innings", params={"balls": 24, "runs": 30, "wickets": 1}
        ).status_code
        == 200
    )
    missing = client.get(
        f"{API}/predictions/first-innings", params={"balls": 60, "runs": 80, "wickets": 2}
    )
    assert missing.status_code == 400
    impossible = {"balls": 60, "runs": 80, "wickets": 2, "recent_runs": 90, "recent_wickets": 1}
    assert client.get(f"{API}/predictions/first-innings", params=impossible).status_code == 400
    assert (
        client.get(
            f"{API}/predictions/first-innings", params={"balls": 120, "runs": 1, "wickets": 0}
        ).status_code
        == 422
    )
    assert (
        client.get(
            f"{API}/predictions/first-innings",
            params={"balls": 6, "runs": 1, "wickets": 0, "gender": "x"},
        ).status_code
        == 422
    )


@pytest.mark.usefixtures("with_models")
def test_chase_calculator(client: TestClient) -> None:
    body = client.get(
        f"{API}/predictions/chase", params={"target": 150, "runs": 100, "balls": 90, "wickets": 3}
    ).json()
    assert 0 < body["win_probability"] < 1
    assert (body["runs_needed"], body["balls_left"], body["required_run_rate"]) == (50, 30, 10.0)
    won = client.get(
        f"{API}/predictions/chase", params={"target": 150, "runs": 150, "balls": 90, "wickets": 3}
    ).json()
    assert won["win_probability"] == 1.0
    all_out = client.get(
        f"{API}/predictions/chase", params={"target": 150, "runs": 100, "balls": 90, "wickets": 10}
    ).json()
    assert all_out["win_probability"] == 0.0


@pytest.mark.usefixtures("with_models")
def test_model_card_endpoint(client: TestClient) -> None:
    card = client.get(f"{API}/predictions/model").json()
    assert card["version"] == train.MODEL_VERSION
    assert card["chase"]["metrics"]["calibration"]


@pytest.mark.usefixtures("with_models")
def test_match_predictions_replay(client: TestClient, db: Session) -> None:
    _load(db, twenty_over_match(), "t20")
    match_id = client.get(f"{API}/matches").json()["items"][0]["id"]
    body = client.get(f"{API}/matches/{match_id}/predictions").json()
    assert body["eligible"] and body["reason"] is None
    first = body["first_innings"]
    assert [p["over"] for p in first] == list(range(21))
    assert first[-1] == {
        "over": 20,
        "balls": 120,
        "runs": 120,
        "wickets": 0,
        "low": 120,
        "median": 120,
        "high": 120,
    }
    assert (body["first_innings_total"], body["target"]) == (120, 121)
    chase = body["chase"]
    assert [p["balls"] for p in chase] == [0, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60, 61]
    assert chase[-1]["win_probability"] == 1.0  # target reached
    assert body["chasing_team"]["name"] == "Beta XI"
    assert body["in_training_data"] is False  # simulated training data ends in 2019


@pytest.mark.usefixtures("with_models")
def test_match_predictions_only_for_eligible_matches(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")  # a 3-over match
    match_id = client.get(f"{API}/matches").json()["items"][0]["id"]
    body = client.get(f"{API}/matches/{match_id}/predictions").json()
    assert body["eligible"] is False and "20-over" in body["reason"]
    assert client.get(f"{API}/matches/999999/predictions").status_code == 404
