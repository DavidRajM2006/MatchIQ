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
    player_id: int | None
    name: str
    dismissal: str
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: float | None


class BowlingEntry(BaseModel):
    player_id: int | None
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


class PartnershipEntry(BaseModel):
    wicket: int
    batter1: str
    batter1_id: int | None
    batter1_runs: int
    batter2: str
    batter2_id: int | None
    batter2_runs: int
    runs: int  # includes extras
    balls: int
    unbroken: bool  # still together when the innings ended


class FallOfWicketEntry(BaseModel):
    wicket: int
    score: int
    player_out: str
    player_out_id: int | None
    overs: str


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
    partnerships: list[PartnershipEntry]
    fall_of_wickets: list[FallOfWicketEntry]


class Scorecard(BaseModel):
    match_id: int
    innings: list[InningsScorecard]
    source: SourceRef


# ----------------------------------------------------------------- players & analytics


class PlayerSearchResult(BaseModel):
    id: int
    name: str
    matches: int
    last_match: date


class BattingCareer(BaseModel):
    match_type: str
    matches: int
    innings: int
    not_outs: int
    runs: int
    balls: int
    highest_score: str | None
    average: float | None
    strike_rate: float | None
    hundreds: int
    fifties: int
    ducks: int
    fours: int
    sixes: int


class BowlingCareer(BaseModel):
    match_type: str
    matches: int
    innings: int
    balls: int
    overs: str | None  # None when the overs mixed 6- and 8-ball lengths
    maidens: int
    runs: int
    wickets: int
    best: str | None
    average: float | None
    economy: float | None
    strike_rate: float | None
    four_wickets: int
    five_wickets: int


class TeamCount(BaseModel):
    team: TeamRef
    matches: int


class PlayerProfile(BaseModel):
    id: int
    name: str
    gender: str | None
    matches: int
    first_match: date | None
    last_match: date | None
    teams: list[TeamCount]
    batting: list[BattingCareer]
    bowling: list[BowlingCareer]
    source: SourceRef


class BattingInningsEntry(BaseModel):
    match_id: int
    date: date
    match_type: str
    opponent: TeamRef
    runs: int
    balls: int
    fours: int
    sixes: int
    not_out: bool


class BowlingInningsEntry(BaseModel):
    match_id: int
    date: date
    match_type: str
    opponent: TeamRef
    overs: str
    maidens: int
    runs: int
    wickets: int


class PlayerInnings(BaseModel):
    """Most recent innings first."""

    batting: list[BattingInningsEntry]
    bowling: list[BowlingInningsEntry]


class BattingLeader(BaseModel):
    rank: int
    player: PlayerRef
    innings: int
    runs: int
    balls: int
    not_outs: int
    highest: int
    average: float | None
    strike_rate: float | None
    hundreds: int
    fifties: int
    fours: int
    sixes: int


class BowlingLeader(BaseModel):
    rank: int
    player: PlayerRef
    innings: int
    balls: int
    overs: str | None
    runs: int
    wickets: int
    average: float | None
    economy: float | None
    strike_rate: float | None
    five_wickets: int


class HeadToHead(BaseModel):
    team: TeamRef
    opponent: TeamRef
    played: int
    won: int
    lost: int
    tied: int
    drawn: int
    no_result: int


class OverPoint(BaseModel):
    over: int  # 1-based, as shown on scoreboards
    runs: int
    wickets: int
    cumulative_runs: int
    cumulative_wickets: int


class InningsProgression(BaseModel):
    number: int
    batting_team: TeamRef
    is_super_over: bool
    overs: list[OverPoint]


class MatchProgression(BaseModel):
    match_id: int
    innings: list[InningsProgression]


# --------------------------------------------------------------------------- teams & venues


class TeamRecord(BaseModel):
    match_type: str
    played: int
    won: int
    lost: int
    tied: int
    drawn: int
    no_result: int
    win_pct: float | None  # won / (played - no result), as a percentage
    first_match: date
    last_match: date


class OpponentRecord(BaseModel):
    opponent: TeamRef
    played: int
    won: int
    lost: int


class TeamProfile(BaseModel):
    team: TeamRead
    records: list[TeamRecord]
    opponents: list[OpponentRecord]  # most frequent first
    top_batters: list[BattingLeader]
    top_bowlers: list[BowlingLeader]
    source: SourceRef


class VenueListItem(VenueRef):
    matches: int


class InningsTotal(BaseModel):
    match_id: int
    date: date
    team: TeamRef
    opponent: TeamRef
    total: int
    wickets: int


class VenueRecord(BaseModel):
    match_type: str
    matches: int
    results: int  # matches with a winner
    won_batting_first: int
    won_batting_second: int
    avg_first_innings: float | None  # matches with a result only
    highest_total: InningsTotal | None
    lowest_all_out: InningsTotal | None  # lowest total with 10 wickets down


class VenueProfile(BaseModel):
    venue: VenueRef
    records: list[VenueRecord]
    top_batters: list[BattingLeader]
    top_bowlers: list[BowlingLeader]
    source: SourceRef
