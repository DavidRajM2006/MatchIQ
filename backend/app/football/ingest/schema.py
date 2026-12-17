"""Pydantic models for the StatsBomb Open Data JSON files (data specification v4).

Strict about what MatchIQ relies on (ids, names, scores, periods, coordinates, xG).
Everything else in an event is kept verbatim in `Event.details`, so no detail of the
source is lost; unknown match/lineup fields are ignored so source additions don't break
imports.
"""

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Named(_Model):
    id: int
    name: str


# --------------------------------------------------------------------------- competitions


class CompetitionSeason(_Model):
    competition_id: int
    season_id: int
    competition_name: str
    country_name: str | None = None
    competition_gender: str
    competition_youth: bool = False
    competition_international: bool = False
    season_name: str


# --------------------------------------------------------------------------- matches


class Manager(_Model):
    id: int
    name: str
    nickname: str | None = None
    dob: date | None = None
    country: Named | None = None

    @property
    def display_name(self) -> str:
        return (self.nickname or self.name).strip()


class MatchTeam(_Model):
    """home_team / away_team: the source prefixes every key; normalise them."""

    id: int
    name: str
    gender: str
    group: str | None = None  # "Group A" in tournaments
    country: Named | None = None
    managers: list[Manager] = []

    @model_validator(mode="before")
    @classmethod
    def _strip_prefix(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for side in ("home_team", "away_team"):
                if f"{side}_id" in data:
                    return {
                        "id": data[f"{side}_id"],
                        "name": data[f"{side}_name"],
                        "gender": data.get(f"{side}_gender", ""),
                        "group": data.get(f"{side}_group"),
                        "country": data.get("country"),
                        "managers": data.get("managers") or [],
                    }
        return data


class MatchCompetition(_Model):
    competition_id: int
    competition_name: str


class MatchSeason(_Model):
    season_id: int
    season_name: str


class MatchMetadata(_Model):
    data_version: str | None = None
    shot_fidelity_version: str | None = None
    xy_fidelity_version: str | None = None


class Place(Named):
    """A stadium or referee: a name with an optional country."""

    country: Named | None = None


class Match(_Model):
    match_id: int
    match_date: date
    kick_off: str | None = None
    competition: MatchCompetition
    season: MatchSeason
    home_team: MatchTeam
    away_team: MatchTeam
    home_score: int = Field(ge=0, le=50)
    away_score: int = Field(ge=0, le=50)
    last_updated: str
    match_week: int | None = None
    competition_stage: Named | None = None
    stadium: Place | None = None
    referee: Place | None = None
    metadata: MatchMetadata | None = None
    match_status: str | None = None
    match_status_360: str | None = None

    @model_validator(mode="after")
    def _distinct_teams(self) -> "Match":
        if self.home_team.id == self.away_team.id:
            raise ValueError("home and away team are the same")
        return self


# --------------------------------------------------------------------------- lineups


class PositionSpell(_Model):
    position: str
    start_reason: str | None = None
    end_reason: str | None = None
    from_: str | None = Field(None, alias="from")  # "MM:SS"
    to: str | None = None
    from_period: int | None = None
    to_period: int | None = None


class Card(_Model):
    card_type: str
    reason: str | None = None
    period: int | None = None
    time: str | None = None


class LineupPlayer(_Model):
    player_id: int
    player_name: str
    player_nickname: str | None = None
    jersey_number: int | None = None
    country: Named | None = None
    positions: list[PositionSpell] = []
    cards: list[Card] = []

    @property
    def display_name(self) -> str:
        """The name people know: StatsBomb's nickname ("Lionel Messi") when it has one."""
        return (self.player_nickname or self.player_name).strip()


class TeamLineup(_Model):
    team_id: int
    team_name: str
    lineup: list[LineupPlayer]


# --------------------------------------------------------------------------- events

PERIODS = {1, 2, 3, 4, 5}


class Shot(_Model):
    statsbomb_xg: float = Field(ge=0, le=1)
    outcome: Named
    end_location: list[float] | None = None
    body_part: Named | None = None
    technique: Named | None = None
    type: Named | None = None
    first_time: bool = False


class Pass(_Model):
    recipient: Named | None = None
    length: float | None = None
    height: Named | None = None
    end_location: list[float] | None = None
    outcome: Named | None = None  # absent = completed
    type: Named | None = None
    body_part: Named | None = None
    cross: bool = False
    shot_assist: bool = False
    goal_assist: bool = False


class Event(_Model):
    id: str
    index: int = Field(ge=1)
    period: int
    minute: int = Field(ge=0, le=200)
    second: int = Field(ge=0, le=59)
    type: Named
    possession: int
    possession_team: Named
    play_pattern: Named | None = None
    team: Named
    player: Named | None = None
    location: list[float] | None = None
    duration: float | None = None
    under_pressure: bool = False
    shot: Shot | None = None
    pass_: Pass | None = Field(None, alias="pass")
    # Everything else, verbatim: the type-specific object ("pass", "shot" with its freeze
    # frame, "carry", "duel", "goalkeeper", "tactics", ...), the player's position,
    # timestamp, related events, counterpress, off_camera, out...
    details: dict[str, Any] = {}

    @model_validator(mode="before")
    @classmethod
    def _collect_details(cls, data: Any) -> Any:
        if isinstance(data, dict):
            core = set(cls.model_fields) - {"shot", "pass_", "details"}
            data = {**data, "details": {k: v for k, v in data.items() if k not in core}}
        return data

    @field_validator("period")
    @classmethod
    def _known_period(cls, v: int) -> int:
        if v not in PERIODS:
            raise ValueError(f"unknown period {v}")
        return v

    @field_validator("location")
    @classmethod
    def _xy(cls, v: list[float] | None) -> list[float] | None:
        if v is not None and len(v) < 2:
            raise ValueError("location needs x and y")
        return v

    @model_validator(mode="after")
    def _shot_has_details(self) -> "Event":
        if self.type.name == "Shot" and self.shot is None:
            raise ValueError(f"shot event {self.id} has no shot details")
        return self


# --------------------------------------------------------------------------- 360 frames


class FramePlayer(_Model):
    teammate: bool  # on the same team as the player performing the event
    actor: bool  # the player performing the event
    keeper: bool
    location: list[float] = Field(min_length=2)


class Frame360(_Model):
    """StatsBomb 360: the players visible on the broadcast at the moment of an event."""

    event_uuid: str
    visible_area: list[float] = []  # polygon as x1, y1, x2, y2, ...
    freeze_frame: list[FramePlayer] = []
