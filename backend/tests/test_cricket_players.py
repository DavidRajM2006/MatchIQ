"""Player identity (register names), formats (T20I vs all T20) and fielding.

Uses the hand-worked synthetic match in cricket_factory.py. In it, B1 takes a catch and
B2 effects a run-out; the variants below turn that catch into a stumping or a
caught-and-bowled, and make the match a T20 international.
"""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.cricket.ingest.loader import Resolver, get_or_create_source, load_match
from app.cricket.ingest.register import apply_register, read_names, read_people
from app.cricket.ingest.schema import MatchFile
from app.shared.models import Person
from tests.cricket_factory import synthetic_match

API = "/api/v1/cricket"


def _load(db: Session, raw: dict[str, Any], external_id: str) -> None:
    load_match(
        db, Resolver(db, get_or_create_source(db)), external_id, MatchFile.model_validate(raw)
    )
    db.commit()


def _pid(db: Session, name: str) -> int:
    return int(db.scalars(select(Person.id).where(Person.name == name)).one())


def _international(raw: dict[str, Any]) -> dict[str, Any]:
    raw["info"]["team_type"] = "international"
    return raw


def _first_wicket(raw: dict[str, Any]) -> dict[str, Any]:
    wicket: dict[str, Any] = raw["innings"][0]["overs"][0]["deliveries"][4]["wickets"][0]
    return wicket


# ------------------------------------------------------------------ register (names)


PEOPLE_CSV = "identifier,name,unique_name,key_cricinfo\nidb1,B1,B1 (2),1\nidb2,B2,B2,2\n"
NAMES_CSV = "identifier,name\nidb1,Bob One\nidb1,Robert One\nidb1,B1\nzzz,Not Imported\n"


def test_register_parsing() -> None:
    assert read_people(PEOPLE_CSV) == {"idb1": "B1 (2)", "idb2": "B2"}
    assert read_names(NAMES_CSV)["idb1"] == {"Bob One", "Robert One", "B1"}


def test_register_makes_players_findable_by_other_names(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    b1 = _pid(db, "B1")
    db.execute(update(Person).where(Person.id == b1).values(external_id="idb1"))
    updated, stored = apply_register(db, read_people(PEOPLE_CSV), read_names(NAMES_CSV))
    db.commit()
    assert (updated, stored) == (1, 2)  # "B1" itself is not stored as an alias

    [hit] = client.get(f"{API}/players", params={"q": "Robert"}).json()
    assert hit["id"] == b1
    assert hit["unique_name"] == "B1 (2)"
    assert hit["also_known_as"] == ["Robert One", "Bob One"]  # longest (fullest) first
    assert hit["team"] == "Beta XI"
    assert client.get(f"{API}/players", params={"q": "B1 (2"}).json()[0]["id"] == b1

    profile = client.get(f"{API}/players/{b1}").json()
    assert profile["also_known_as"] == ["Robert One", "Bob One"]

    # Re-applying replaces aliases instead of duplicating them.
    apply_register(db, read_people(PEOPLE_CSV), read_names(NAMES_CSV))
    db.commit()
    assert client.get(f"{API}/players/{b1}").json()["also_known_as"] == ["Robert One", "Bob One"]


# ------------------------------------------------------------------ formats


def test_t20_internationals_appear_as_t20i_and_inside_all_t20(
    client: TestClient, db: Session
) -> None:
    _load(db, _international(synthetic_match()), "syn-int")
    _load(db, synthetic_match(), "syn-club")  # a league match: T20 only
    a3 = _pid(db, "A3")  # 7* in each match
    batting = {r["match_type"]: r for r in client.get(f"{API}/players/{a3}").json()["batting"]}
    assert list(batting) == ["T20I", "T20"]
    assert (batting["T20I"]["matches"], batting["T20I"]["runs"]) == (1, 7)
    assert (batting["T20"]["matches"], batting["T20"]["runs"]) == (2, 14)

    t20i = client.get(f"{API}/players/{a3}", params={"match_type": "T20I"}).json()["batting"]
    assert [(r["match_type"], r["runs"]) for r in t20i] == [("T20I", 7), ("T20", 7)]

    leaders = client.get(f"{API}/leaders/batting", params={"match_type": "T20I"}).json()
    assert {r["player"]["name"]: r["runs"] for r in leaders}["A3"] == 7
    leaders = client.get(f"{API}/leaders/batting", params={"match_type": "T20"}).json()
    assert {r["player"]["name"]: r["runs"] for r in leaders}["A3"] == 14

    assert client.get(f"{API}/matches", params={"match_type": "T20I"}).json()["total"] == 1
    assert client.get(f"{API}/matches", params={"match_type": "T20"}).json()["total"] == 2


# ------------------------------------------------------------------ fielding


def _fielding(client: TestClient, pid: int) -> dict[str, Any]:
    rows = client.get(f"{API}/players/{pid}").json()["fielding"]
    return {
        r["match_type"]: (r["matches"], r["catches"], r["stumpings"], r["run_outs"]) for r in rows
    }


def test_catches_and_run_outs(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    assert _fielding(client, _pid(db, "B1")) == {"T20": (1, 1, 0, 0)}
    assert _fielding(client, _pid(db, "B2")) == {"T20": (1, 0, 0, 1)}
    # Played but took nothing: a real zero, still shown.
    assert _fielding(client, _pid(db, "B4")) == {"T20": (1, 0, 0, 0)}


def test_stumpings_and_caught_and_bowled(client: TestClient, db: Session) -> None:
    stumped = synthetic_match()
    _first_wicket(stumped).update(kind="stumped")
    _load(db, stumped, "syn-st")
    cab = synthetic_match()
    w = _first_wicket(cab)
    w["kind"] = "caught and bowled"
    w.pop("fielders")
    _load(db, cab, "syn-cb")
    assert _fielding(client, _pid(db, "B1")) == {"T20": (2, 0, 1, 0)}
    assert _fielding(client, _pid(db, "B3")) == {"T20": (2, 1, 0, 0)}  # bowler's own catch


def test_substitute_catches_are_not_credited(client: TestClient, db: Session) -> None:
    raw = synthetic_match()
    _first_wicket(raw)["fielders"] = [{"name": "B1", "substitute": True}]
    _load(db, raw, "syn-sub")
    assert _fielding(client, _pid(db, "B1")) == {"T20": (1, 0, 0, 0)}
