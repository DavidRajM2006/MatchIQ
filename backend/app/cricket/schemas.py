from datetime import date

from pydantic import BaseModel

from app.shared.models import DataKind


class SourceRef(BaseModel):
    """Provenance attached to every cricket response (requirement: always show the source)."""

    slug: str
    name: str
    kind: DataKind
    attribution: str


class TeamRef(BaseModel):
    id: int
    name: str


class TeamRead(TeamRef):
    gender: str


class PlayerRef(BaseModel):
    id: int
    name: str


class VenueRef(BaseModel):
    id: int
    name: str
    city: str | None


class Outcome(BaseModel):
    winner: TeamRef | None
    result: str | None  # draw | tie | no result (when there is no winner)
    win_by_runs: int | None
    win_by_wickets: int | None
    win_by_innings: bool
    method: str | None
    super_over_winner: TeamRef | None
    summary: str


class MatchSummary(BaseModel):
    id: int
    match_type: str
    gender: str
    team_type: str
    season: str
    start_date: date
    end_date: date
    event_name: str | None
    teams: list[TeamRef]
    venue: VenueRef | None
    outcome: Outcome


class Squad(BaseModel):
    team: TeamRef
    players: list[PlayerRef]


class MatchDetail(MatchSummary):
    event_match_number: int | None
    balls_per_over: int
    scheduled_overs: int | None
    toss_winner: TeamRef
    toss_decision: str
    squads: list[Squad]
    source: SourceRef


class BattingEntry(BaseModel):
    name: str
    dismissal: str
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: float | None


class BowlingEntry(BaseModel):
    name: str
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: float | None
    wides: int
    noballs: int


class ExtrasBreakdown(BaseModel):
    byes: int
    legbyes: int
    wides: int
    noballs: int
    penalty: int
    total: int


class InningsScorecard(BaseModel):
    number: int
    batting_team: TeamRef
    is_super_over: bool
    declared: bool
    forfeited: bool
    total: int
    wickets: int
    overs: str
    target_runs: int | None
    penalty_runs_pre: int
    penalty_runs_post: int
    extras: ExtrasBreakdown
    batting: list[BattingEntry]
    did_not_bat: list[str]
    bowling: list[BowlingEntry]


class Scorecard(BaseModel):
    match_id: int
    innings: list[InningsScorecard]
    source: SourceRef
