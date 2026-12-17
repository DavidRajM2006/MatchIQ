from datetime import date

from pydantic import BaseModel

from app.shared.schemas import PlayerRef, SourceRef, TeamRead, TeamRef, VenueRef

__all__ = ["PlayerRef", "SourceRef", "TeamRead", "TeamRef", "VenueRef"]  # re-exported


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
    # Tell apart people who share a name: "Rohit Sharma (2)", other names, main team.
    unique_name: str | None
    also_known_as: list[str]
    team: str | None
    matches: int
    last_match: date


class FieldingCareer(BaseModel):
    match_type: str
    matches: int
    catches: int
    stumpings: int
    run_outs: int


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
    unique_name: str | None
    also_known_as: list[str]
    gender: str | None
    matches: int
    first_match: date | None
    last_match: date | None
    teams: list[TeamCount]
    batting: list[BattingCareer]
    bowling: list[BowlingCareer]
    fielding: list[FieldingCareer]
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


# --------------------------------------------------------------------------- predictions


class Period(BaseModel):
    matches: int
    rows: int
    first: date
    last: date


class PhaseError(BaseModel):
    model_mae: float
    baseline_mae: float


class ProjectionMetrics(BaseModel):
    train: Period
    test: Period
    mae_runs: float
    baseline_mae_runs: float
    baseline: str
    by_phase: dict[str, PhaseError]
    range_coverage: float  # share of real totals inside the predicted range
    range_avg_width_runs: float


class CalibrationBin(BaseModel):
    lower: float
    upper: float
    predicted: float
    observed: float
    count: int


class ChaseMetrics(BaseModel):
    train: Period
    test: Period
    log_loss: float
    brier: float
    accuracy: float
    baseline: str
    baseline_log_loss: float
    baseline_brier: float
    chasing_win_rate: float
    calibration: list[CalibrationBin]


class ProjectionModelInfo(BaseModel):
    description: str
    inputs: list[str]
    algorithm: str
    metrics: ProjectionMetrics


class ChaseModelInfo(BaseModel):
    description: str
    inputs: list[str]
    algorithm: str
    metrics: ChaseMetrics


class ModelCard(BaseModel):
    """Everything needed to judge the predictions: data, method, accuracy, limitations."""

    version: str
    trained_at: str
    test_from: date
    data_to: date
    eligible_matches: int
    limitations: list[str]
    projection: ProjectionModelInfo
    chase: ChaseModelInfo


class ProjectionResult(BaseModel):
    low: int
    median: int
    high: int
    run_rate_projection: int | None  # the scoreboard's projection, for comparison
    model_version: str


class ChaseResult(BaseModel):
    win_probability: float
    runs_needed: int
    balls_left: int
    required_run_rate: float | None
    model_version: str


class ProjectionPoint(BaseModel):
    over: int  # overs completed (the last point may be a part over)
    balls: int
    runs: int
    wickets: int
    low: int
    median: int
    high: int


class ChasePoint(BaseModel):
    over: int
    balls: int
    runs: int
    wickets: int
    win_probability: float


class MatchPredictions(BaseModel):
    match_id: int
    eligible: bool
    reason: str | None  # why not, when not eligible
    model_version: str | None
    in_training_data: bool  # a replay of a match the model learned from
    first_innings_team: TeamRef | None
    chasing_team: TeamRef | None
    first_innings_total: int | None
    target: int | None
    first_innings: list[ProjectionPoint]
    chase: list[ChasePoint]
