"""An INVENTED match in StatsBomb Open Data format, for tests. Not real data: the StatsBomb
licence forbids redistributing their files, so no real file is committed.

Home FC 2-1 Away FC, worked out by hand:
  10:00  H9 scores (xG 0.35)                       1-0
  29:00  A1 pass (shot assist) -> A9 shot saved (xG 0.12)
  30:00  A10 scores (xG 0.50) from A1's goal-assist pass       1-1
  60:00  H12 replaces H11
  70:00  A4 own goal                               2-1
  80:00  H12 shot off target (xG 0.05)
  93:10  full time
Passes: home 2 (1 complete), away 2 (both complete).
Minutes (scheduled clock, stoppage not counted): starters 90, H11 60, H12 30.
Also: H4 wins a tackle, H10 completes a dribble, A5 intercepts, A4 is booked.
H9's full name is "H9" but he is known as "Nine" (nickname), from "Homeland".
Detail: Home FC (from Homeland) play 4-3-3 under manager "Boss H" ("The Boss"); Away FC
play 4-4-2 under "Boss A". The referee is from Refland, the stadium in Homeland. H9's goal
has a freeze frame (the keeper A1 and defender A5); frames() gives 360 frames for two events.
"""

import copy
from typing import Any

HOME = {"id": 1, "name": "Home FC"}
AWAY = {"id": 2, "name": "Away FC"}


def _player(team: str, n: int) -> dict[str, Any]:
    base = 100 if team == "H" else 200
    return {"id": base + n, "name": f"{team}{n}"}


def competition_season() -> dict[str, Any]:
    return {
        "competition_id": 900,
        "season_id": 901,
        "competition_name": "Invented Cup",
        "country_name": "Nowhere",
        "competition_gender": "male",
        "competition_youth": False,
        "competition_international": True,
        "season_name": "2030",
    }


def match(**overrides: Any) -> dict[str, Any]:
    m = {
        "match_id": 5001,
        "match_date": "2030-06-01",
        "kick_off": "18:00:00.000",
        "competition": {"competition_id": 900, "competition_name": "Invented Cup"},
        "season": {"season_id": 901, "season_name": "2030"},
        "home_team": {
            "home_team_id": 1,
            "home_team_name": "Home FC",
            "home_team_gender": "male",
            "home_team_group": None,
            "country": {"id": 1, "name": "Homeland"},
            "managers": [
                {
                    "id": 31,
                    "name": "Boss Home Full",
                    "nickname": "Boss H",
                    "dob": "1970-01-01",
                    "country": {"id": 1, "name": "Homeland"},
                }
            ],
        },
        "away_team": {
            "away_team_id": 2,
            "away_team_name": "Away FC",
            "away_team_gender": "male",
            "managers": [{"id": 32, "name": "Boss A", "nickname": None, "country": None}],
        },
        "home_score": 2,
        "away_score": 1,
        "last_updated": "2030-06-02T10:00:00.000",
        "match_week": 1,
        "competition_stage": {"id": 1, "name": "Final"},
        "stadium": {"id": 77, "name": "Invented Arena", "country": {"id": 1, "name": "Homeland"}},
        "referee": {"id": 5, "name": "A Referee", "country": {"id": 9, "name": "Refland"}},
        "metadata": {"data_version": "1.1.0", "shot_fidelity_version": "2"},
    }
    m.update(overrides)
    return m


def lineups() -> list[dict[str, Any]]:
    def starter(team: str, n: int, to: str | None = None) -> dict[str, Any]:
        p = _player(team, n)
        spell = {
            "position": "Center Forward" if n == 9 else "Midfield",
            "from": "00:00",
            "to": to,
            "from_period": 1,
            "to_period": 2 if to else None,
            "start_reason": "Starting XI",
        }
        return {
            "player_id": p["id"],
            "player_name": p["name"],
            "jersey_number": n,
            "positions": [spell],
        }

    home = [starter("H", n, "60:00" if n == 11 else None) for n in range(1, 12)]
    # H9's full name is "H9"; he is known as "Nine" (like "Lionel Messi" for his full name).
    home[8].update(player_nickname="Nine", country={"id": 1, "name": "Homeland"})
    home.append(
        {
            "player_id": 112,
            "player_name": "H12",
            "jersey_number": 12,
            "positions": [
                {
                    "position": "Left Wing",
                    "from": "60:00",
                    "to": None,
                    "from_period": 2,
                    "start_reason": "Substitution - On (Tactical)",
                }
            ],
        }
    )
    away = [starter("A", n) for n in range(1, 12)]
    away[3]["cards"] = [{"time": "70:30", "card_type": "Yellow Card", "period": 2}]  # A4
    away.append(
        {"player_id": 212, "player_name": "A12", "jersey_number": 12, "positions": []}
    )  # unused
    return [
        {"team_id": 1, "team_name": "Home FC", "lineup": home},
        {"team_id": 2, "team_name": "Away FC", "lineup": away},
    ]


class _Events:
    def __init__(self, match_id: int) -> None:
        self.match_id = match_id
        self.rows: list[dict[str, Any]] = []
        self.possession = 1

    def add(
        self,
        type_: str,
        team: dict[str, Any],
        period: int,
        minute: int,
        second: int = 0,
        player: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
        **extra: Any,
    ) -> None:
        idx = len(self.rows) + 1
        row: dict[str, Any] = {
            "id": f"{self.match_id:08d}-0000-0000-0000-{idx:012d}",  # unique per match
            "index": idx,
            "period": period,
            "timestamp": "00:00:00.000",
            "minute": minute,
            "second": second,
            "type": {"id": 0, "name": type_},
            "possession": self.possession,
            "possession_team": team,
            "play_pattern": {"id": 1, "name": "Regular Play"},
            "team": team,
        }
        if player:
            row["player"] = player
        row.update(extra)
        row.update(details or {})
        self.rows.append(row)


def _shot(xg: float, outcome: str, **extra: Any) -> dict[str, Any]:
    return {
        "statsbomb_xg": xg,
        "outcome": {"id": 0, "name": outcome},
        "end_location": [120, 40, 1.0],
        "body_part": {"id": 0, "name": "Right Foot"},
        "type": {"id": 87, "name": "Open Play"},
        **extra,
    }


def events(shootout: bool = False, match_id: int = 5001) -> list[dict[str, Any]]:
    e = _Events(match_id)
    e.add("Starting XI", HOME, 1, 0, tactics={"formation": 433, "lineup": []})
    e.add("Starting XI", AWAY, 1, 0, tactics={"formation": 442, "lineup": []})
    e.add("Half Start", HOME, 1, 0)
    e.add(
        "Pass",
        HOME,
        1,
        1,
        player=_player("H", 1),
        location=[60.0, 40.0],
        details={
            "pass": {"recipient": _player("H", 2), "length": 14.1, "end_location": [70.0, 30.0]}
        },
    )
    e.add(
        "Pass",
        HOME,
        1,
        2,
        player=_player("H", 2),
        location=[70.0, 30.0],
        details={
            "pass": {
                "length": 20.0,
                "end_location": [90.0, 30.0],
                "outcome": {"id": 9, "name": "Incomplete"},
            }
        },
    )
    e.add(
        "Shot",
        HOME,
        1,
        10,
        player=_player("H", 9),
        location=[108.0, 40.0],
        shot=_shot(
            0.35,
            "Goal",
            freeze_frame=[
                {
                    "location": [119.0, 40.0],
                    "player": _player("A", 1),
                    "position": {"id": 1, "name": "Goalkeeper"},
                    "teammate": False,
                },
                {
                    "location": [112.0, 38.0],
                    "player": _player("A", 5),
                    "position": {"id": 3, "name": "Right Center Back"},
                    "teammate": False,
                },
            ],
        ),
        position={"id": 23, "name": "Center Forward"},
    )
    e.possession += 1
    e.add(
        "Pass",
        AWAY,
        1,
        29,
        player=_player("A", 1),
        location=[80.0, 20.0],
        details={
            "pass": {
                "recipient": _player("A", 9),
                "length": 25.0,
                "end_location": [105.0, 30.0],
                "shot_assist": True,
            }
        },
    )
    e.add(
        "Shot",
        AWAY,
        1,
        29,
        5,
        player=_player("A", 9),
        location=[105.0, 30.0],
        shot=_shot(0.12, "Saved"),
    )
    e.add(
        "Pass",
        AWAY,
        1,
        30,
        player=_player("A", 1),
        location=[90.0, 60.0],
        details={
            "pass": {
                "recipient": _player("A", 10),
                "length": 18.0,
                "end_location": [110.0, 45.0],
                "goal_assist": True,
                "cross": True,
            }
        },
    )
    e.add(
        "Shot",
        AWAY,
        1,
        30,
        4,
        player=_player("A", 10),
        location=[110.0, 45.0],
        shot=_shot(0.50, "Goal"),
    )
    e.add(
        "Carry",
        AWAY,
        1,
        31,
        player=_player("A", 3),
        location=[50.0, 40.0],
        carry={"end_location": [60.0, 42.0]},
    )
    e.add(
        "Duel",
        HOME,
        1,
        32,
        player=_player("H", 4),
        location=[40.0, 40.0],
        duel={"type": {"id": 11, "name": "Tackle"}, "outcome": {"id": 4, "name": "Won"}},
    )
    e.add(
        "Dribble",
        HOME,
        1,
        33,
        player=_player("H", 10),
        location=[70.0, 30.0],
        dribble={"outcome": {"id": 8, "name": "Complete"}},
    )
    e.add("Interception", AWAY, 1, 34, player=_player("A", 5), location=[30.0, 50.0])
    e.add("Half End", HOME, 1, 46)
    e.add("Half Start", HOME, 2, 45)
    e.possession += 1
    e.add(
        "Substitution",
        HOME,
        2,
        60,
        player=_player("H", 11),
        substitution={"replacement": _player("H", 12), "outcome": {"id": 103, "name": "Tactical"}},
    )
    e.add("Own Goal Against", AWAY, 2, 70, player=_player("A", 4), location=[3.0, 40.0])
    e.add("Own Goal For", HOME, 2, 70, location=[117.0, 40.0])
    e.add(
        "Shot",
        HOME,
        2,
        80,
        player=_player("H", 12),
        location=[95.0, 50.0],
        shot=_shot(0.05, "Off T"),
    )
    e.add("Half End", HOME, 2, 93, 10)
    if shootout:
        e.add(
            "Shot",
            HOME,
            5,
            120,
            player=_player("H", 9),
            location=[108.0, 40.0],
            shot=_shot(0.78, "Goal", type={"id": 88, "name": "Penalty"}),
        )
        e.add(
            "Shot",
            AWAY,
            5,
            120,
            30,
            player=_player("A", 9),
            location=[108.0, 40.0],
            shot=_shot(0.78, "Saved", type={"id": 88, "name": "Penalty"}),
        )
    return copy.deepcopy(e.rows)


def event_uuid(idx: int, match_id: int = 5001) -> str:
    return f"{match_id:08d}-0000-0000-0000-{idx:012d}"


def frames() -> list[dict[str, Any]]:
    """360 frames for events 4 (H1's pass) and 6 (H9's goal), plus one for an unknown event."""
    return [
        {
            "event_uuid": event_uuid(4),
            "visible_area": [50.0, 0.0, 90.0, 0.0, 90.0, 80.0, 50.0, 80.0, 50.0, 0.0],
            "freeze_frame": [
                {"teammate": True, "actor": True, "keeper": False, "location": [60.0, 40.0]},
                {"teammate": False, "actor": False, "keeper": False, "location": [65.0, 35.5]},
            ],
        },
        {
            "event_uuid": event_uuid(6),
            "visible_area": [100.0, 0.0, 120.0, 0.0, 120.0, 80.0, 100.0, 0.0],
            "freeze_frame": [
                {"teammate": False, "actor": False, "keeper": True, "location": [119.0, 40.0]},
            ],
        },
        {"event_uuid": "not-an-event", "visible_area": [], "freeze_frame": []},
    ]
