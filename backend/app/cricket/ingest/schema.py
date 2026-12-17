"""Pydantic models describing the parts of the Cricsheet JSON format (v1.x) that we import.

Format reference: https://cricsheet.org/format/json/
Unknown keys are ignored (e.g. reviews, powerplays, replacements are not imported yet),
but everything we *do* import is type-checked and cross-checked, so a malformed file is
rejected with a clear message instead of producing wrong statistics.
"""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.cricket.models import WICKET_KINDS

WicketKind = Literal[WICKET_KINDS]  # type: ignore[valid-type]


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Meta(_Model):
    data_version: str
    revision: int = Field(ge=1)

    @model_validator(mode="after")
    def _supported_version(self) -> Self:
        if not self.data_version.startswith("1."):
            raise ValueError(f"unsupported Cricsheet data_version {self.data_version!r}")
        return self


class Event(_Model):
    name: str
    match_number: int | None = None


class Toss(_Model):
    winner: str
    decision: Literal["bat", "field"]


class OutcomeBy(_Model):
    runs: int | None = None
    wickets: int | None = None
    innings: int | None = None


class Outcome(_Model):
    winner: str | None = None
    by: OutcomeBy | None = None
    result: Literal["draw", "tie", "no result"] | None = None
    method: str | None = None
    eliminator: str | None = None  # super-over winner

    @model_validator(mode="after")
    def _winner_xor_result(self) -> Self:
        if (self.winner is None) == (self.result is None):
            raise ValueError("outcome must have exactly one of 'winner' or 'result'")
        return self


class Registry(_Model):
    people: dict[str, str]
    venues: dict[str, str] = {}


class Info(_Model):
    balls_per_over: int = Field(ge=1, le=10)
    city: str | None = None
    dates: list[date] = Field(min_length=1)
    event: Event | None = None
    gender: str
    match_type: str
    overs: int | None = None
    players: dict[str, list[str]]
    registry: Registry
    season: str | int
    team_type: str
    teams: list[str] = Field(min_length=2, max_length=2)
    toss: Toss
    venue: str | None = None
    outcome: Outcome


class Runs(_Model):
    batter: int = Field(ge=0)
    extras: int = Field(ge=0)
    total: int = Field(ge=0)
    non_boundary: bool = False


class Extras(_Model):
    wides: int = Field(0, ge=0)
    noballs: int = Field(0, ge=0)
    byes: int = Field(0, ge=0)
    legbyes: int = Field(0, ge=0)
    penalty: int = Field(0, ge=0)


class Fielder(_Model):
    # Cricsheet omits the name when an unidentified substitute took the catch.
    name: str | None = None
    substitute: bool = False

    @model_validator(mode="after")
    def _named_or_substitute(self) -> Self:
        if self.name is None and not self.substitute:
            raise ValueError("fielder has no name and is not marked as a substitute")
        return self


class Wicket(_Model):
    player_out: str
    kind: WicketKind
    fielders: list[Fielder] = []


class Delivery(_Model):
    batter: str
    bowler: str
    non_striker: str
    runs: Runs
    extras: Extras = Extras()
    wickets: list[Wicket] = []

    @model_validator(mode="after")
    def _runs_add_up(self) -> Self:
        e = self.extras
        extras_sum = e.wides + e.noballs + e.byes + e.legbyes + e.penalty
        if extras_sum != self.runs.extras:
            raise ValueError(f"extras breakdown {extras_sum} != runs.extras {self.runs.extras}")
        if self.runs.batter + self.runs.extras != self.runs.total:
            raise ValueError("runs.batter + runs.extras != runs.total")
        return self


class Over(_Model):
    over: int = Field(ge=0)
    deliveries: list[Delivery]


class Target(_Model):
    runs: int | None = None
    overs: float | None = None


class PenaltyRuns(_Model):
    pre: int = 0
    post: int = 0


class Innings(_Model):
    team: str
    overs: list[Over] = []
    declared: bool = False
    forfeited: bool = False
    super_over: bool = False
    target: Target | None = None
    penalty_runs: PenaltyRuns = PenaltyRuns()


class MatchFile(_Model):
    meta: Meta
    info: Info
    innings: list[Innings] = []

    @model_validator(mode="after")
    def _names_resolve(self) -> Self:
        """Every team and person we reference must be declared in the file itself."""
        teams = set(self.info.teams)
        known = self.info.registry.people
        for name in (self.info.toss.winner, self.info.outcome.winner, self.info.outcome.eliminator):
            if name is not None and name not in teams:
                raise ValueError(f"team {name!r} is not one of {sorted(teams)}")
        seen: dict[str, str] = {}
        for team, players in self.info.players.items():
            if team not in teams:
                raise ValueError(f"players listed for unknown team {team!r}")
            for p in players:
                # Two different people with the same name in one match cannot be told apart
                # in the ball-by-ball data, so their statistics would be mixed up.
                if p in seen and seen[p] != team:
                    raise ValueError(f"ambiguous player name {p!r} appears in both teams")
                seen[p] = team
            for p in players:
                if p not in known:
                    raise ValueError(f"player {p!r} missing from registry")
        for inn in self.innings:
            if inn.team not in teams:
                raise ValueError(f"innings for unknown team {inn.team!r}")
            for over in inn.overs:
                for d in over.deliveries:
                    for p in (d.batter, d.bowler, d.non_striker):
                        if p not in known:
                            raise ValueError(f"{p!r} (over {over.over}) missing from registry")
                    for w in d.wickets:
                        if w.player_out not in known:
                            raise ValueError(f"dismissed {w.player_out!r} missing from registry")
        return self
