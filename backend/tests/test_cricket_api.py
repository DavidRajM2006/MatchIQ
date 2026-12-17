import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.cricket.ingest.loader import Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from tests.cricket_factory import synthetic_match

FIXTURES = Path(__file__).parent / "fixtures" / "cricsheet"


def _load(db: Session, raw: dict[str, Any], external_id: str) -> None:
    source = get_or_create_source(db)
    load_match(db, Resolver(db, source), external_id, MatchFile.model_validate(raw))
    db.commit()


def _first_match_id(client: TestClient) -> int:
    return int(client.get("/api/v1/cricket/matches").json()["items"][0]["id"])


def test_match_list_and_filters(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    body = client.get("/api/v1/cricket/matches").json()
    assert body["total"] == 1
    item = body["items"][0]
    assert [t["name"] for t in item["teams"]] == ["Alpha XI", "Beta XI"]
    assert item["outcome"]["summary"] == "Beta XI won by 10 wickets"
    assert item["venue"]["name"] == "Synthetic Oval"

    assert client.get("/api/v1/cricket/matches", params={"match_type": "Test"}).json()["total"] == 0
    team_id = item["teams"][0]["id"]
    assert client.get("/api/v1/cricket/matches", params={"team_id": team_id}).json()["total"] == 1


def test_match_detail_includes_squads_and_source(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    body = client.get(f"/api/v1/cricket/matches/{_first_match_id(client)}").json()
    assert body["toss_decision"] == "bat"
    assert [p["name"] for p in body["squads"][0]["players"]] == [f"A{i}" for i in range(1, 7)]
    assert body["source"]["slug"] == "cricsheet"
    assert body["source"]["kind"] == "historical"


def test_synthetic_scorecard_matches_hand_calculation(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    card = client.get(f"/api/v1/cricket/matches/{_first_match_id(client)}/scorecard").json()
    first, second = card["innings"]

    assert (first["total"], first["wickets"], first["overs"]) == (20, 2, "3.0")
    assert first["extras"] == {
        "byes": 2,
        "legbyes": 1,
        "wides": 1,
        "noballs": 1,
        "penalty": 0,
        "total": 5,
    }
    bat = {b["name"]: b for b in first["batting"]}
    assert list(bat) == ["A1", "A2", "A3", "A4", "A5"]  # order they came in
    assert (bat["A1"]["runs"], bat["A1"]["balls"], bat["A1"]["fours"]) == (4, 3, 1)
    assert bat["A1"]["dismissal"] == "run out (B2)"
    assert bat["A2"]["dismissal"] == "c B1 b B3"
    assert (bat["A3"]["runs"], bat["A3"]["balls"], bat["A3"]["sixes"]) == (7, 3, 1)
    assert bat["A3"]["dismissal"] == "not out"
    assert (bat["A4"]["runs"], bat["A4"]["balls"], bat["A4"]["fours"]) == (4, 6, 0)
    assert bat["A4"]["dismissal"] == "retired hurt"
    assert first["did_not_bat"] == ["A6"]

    bowl = {b["name"]: b for b in first["bowling"]}
    assert bowl["B3"] == {
        "player_id": bowl["B3"]["player_id"],
        "name": "B3",
        "overs": "2.0",
        "maidens": 1,
        "runs": 13,
        "wickets": 1,
        "economy": 6.5,
        "wides": 1,
        "noballs": 1,
    }
    assert (bowl["B4"]["overs"], bowl["B4"]["runs"], bowl["B4"]["wickets"]) == ("1.0", 4, 0)

    assert (second["total"], second["wickets"], second["overs"], second["target_runs"]) == (
        22,
        0,
        "0.4",
        21,
    )


def test_real_match_scorecard_is_internally_consistent(client: TestClient, db: Session) -> None:
    raw = json.loads((FIXTURES / "1525667.json").read_text(encoding="utf-8"))
    _load(db, raw, "1525667")
    match_id = _first_match_id(client)
    detail = client.get(f"/api/v1/cricket/matches/{match_id}").json()
    card = client.get(f"/api/v1/cricket/matches/{match_id}/scorecard").json()

    for inn in card["innings"]:
        batting_runs = sum(b["runs"] for b in inn["batting"])
        assert batting_runs + inn["extras"]["total"] == inn["total"]
        bowler_runs = sum(b["runs"] for b in inn["bowling"])
        not_charged = inn["extras"]["byes"] + inn["extras"]["legbyes"] + inn["extras"]["penalty"]
        assert bowler_runs + not_charged == inn["total"]
        assert sum(b["wickets"] for b in inn["bowling"]) <= inn["wickets"] <= 10

    # Cross-check our derived totals against the outcome stated in the source file.
    first, second = card["innings"]
    outcome = detail["outcome"]
    assert outcome["winner"]["name"] == second["batting_team"]["name"]
    assert second["total"] > first["total"]
    assert 10 - second["wickets"] == outcome["win_by_wickets"]


def test_unknown_match_is_404(client: TestClient) -> None:
    r = client.get("/api/v1/cricket/matches/999999")
    assert r.status_code == 404
    assert r.headers["content-type"] == "application/problem+json"
    assert client.get("/api/v1/cricket/matches/999999/scorecard").status_code == 404


def test_input_validation(client: TestClient) -> None:
    assert client.get("/api/v1/cricket/matches/0").status_code == 422
    assert client.get("/api/v1/cricket/matches", params={"limit": 1000}).status_code == 422
    assert client.get("/api/v1/cricket/matches", params={"date_from": "nope"}).status_code == 422
    assert client.get("/api/v1/cricket/teams", params={"q": "x"}).status_code == 422


def test_team_search_treats_wildcards_literally(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    assert [t["name"] for t in client.get("/api/v1/cricket/teams", params={"q": "lph"}).json()] == [
        "Alpha XI"
    ]
    assert client.get("/api/v1/cricket/teams", params={"q": "%%"}).json() == []


def test_seasons_lists_distinct_seasons(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    assert client.get("/api/v1/cricket/seasons").json() == ["2026"]
    assert client.get("/api/v1/cricket/seasons", params={"match_type": "Test"}).json() == []


def test_substitute_fielders_are_shown_as_sub(client: TestClient, db: Session) -> None:
    raw = synthetic_match()
    over0 = raw["innings"][0]["overs"][0]["deliveries"]
    over0[4]["wickets"][0]["fielders"] = [{"substitute": True}]  # unidentified substitute
    over0[7]["wickets"][0]["fielders"] = [{"name": "B6", "substitute": True}]
    _load(db, raw, "syn-sub")
    card = client.get(f"/api/v1/cricket/matches/{_first_match_id(client)}/scorecard").json()
    bat = {b["name"]: b for b in card["innings"][0]["batting"]}
    assert bat["A2"]["dismissal"] == "c sub b B3"
    assert bat["A1"]["dismissal"] == "run out (sub (B6))"


def test_innings_penalty_runs_count_towards_total(client: TestClient, db: Session) -> None:
    raw = synthetic_match()
    raw["innings"][1]["penalty_runs"] = {"pre": 5}  # e.g. awarded for a ball-tampering offence
    _load(db, raw, "syn-pen")
    match_id = _first_match_id(client)
    second = client.get(f"/api/v1/cricket/matches/{match_id}/scorecard").json()["innings"][1]
    assert second["total"] == 27
    assert (second["extras"]["penalty"], second["extras"]["total"]) == (5, 5)
    batting = sum(b["runs"] for b in second["batting"])
    assert batting + second["extras"]["total"] == second["total"]
    prog = client.get(f"/api/v1/cricket/matches/{match_id}/progression").json()["innings"][1]
    assert prog["overs"][-1]["cumulative_runs"] == 27
