"""Football API response shapes."""

from datetime import date
from typing import Any

from pydantic import BaseModel

from app.shared.schemas import PlayerRef, SourceRef, TeamRef, VenueRef


class SeasonRead(BaseModel):
    id: int
    name: str
    matches: int
    complete: bool  # every match of the season is in the data (see coverage.py)


class CompetitionRead(BaseModel):
    id: int
    name: str
    country: str | None
    gender: str
    is_international: bool
    seasons: list[SeasonRead]


class CompetitionRef(BaseModel):
    id: int
    name: str


class SeasonRef(BaseModel):
    id: int
    name: str


class FootballMatchSummary(BaseModel):
    id: int
    match_date: date
    competition: CompetitionRef
    season: SeasonRef
    stage: str | None
    home_team: TeamRef
    away_team: TeamRef
    home_score: int
    away_score: int
    home_penalties: int | None
    away_penalties: int | None
    venue: VenueRef | None
    summary: str  # e.g. "Argentina 3-3 France (Argentina won 4-2 on penalties)"


class TeamMatchStats(BaseModel):
    team: TeamRef
    goals: int
    xg: float
    shots: int
    shots_on_target: int
    passes: int
    passes_completed: int
    pass_accuracy: float | None  # percentage
    possession: float | None  # share of passes attempted, percentage
    corners: int
    fouls: int
    dribbles_completed: int
    tackles_won: int
    interceptions: int
    clearances: int
    pressures: int
    ball_recoveries: int
    saves: int
    yellow_cards: int
    red_cards: int


class GoalEntry(BaseModel):
    period: int
    minute: int
    second: int
    team: TeamRef  # the team the goal counts for
    scorer: PlayerRef | None
    own_goal: bool
    penalty: bool
    xg: float | None  # null for own goals


class PositionSpellRead(BaseModel):
    position: str
    from_clock: str | None  # "MM:SS" on the match clock
    to_clock: str | None  # null: until the final whistle
    from_period: int | None
    to_period: int | None
    start_reason: str | None
    end_reason: str | None


class CardRead(BaseModel):
    card_type: str
    reason: str | None
    period: int | None
    clock: str | None


class LineupEntry(BaseModel):
    player: PlayerRef
    jersey_number: int | None
    position: str | None
    started: bool
    minutes: int | None
    positions: list[PositionSpellRead]
    cards: list[CardRead]


class TeamLineup(BaseModel):
    team: TeamRef
    players: list[LineupEntry]  # starters first, then substitutes


class ManagerRead(BaseModel):
    id: int
    name: str
    full_name: str | None
    country: str | None


class TeamManagers(BaseModel):
    team: TeamRef
    formation: str | None  # starting formation, e.g. "433"
    managers: list[ManagerRead]


class TimelineEntry(BaseModel):
    """Goals, cards and substitutions in match order."""

    period: int
    minute: int
    second: int
    kind: str  # goal | own_goal | penalty_goal | yellow_card | second_yellow | red_card | sub
    team: TeamRef
    player: PlayerRef | None  # scorer, booked player, or player coming off
    other: PlayerRef | None  # substitute coming on
    detail: str | None  # card reason, substitution reason


class FootballMatchDetail(FootballMatchSummary):
    kick_off: str | None
    referee: str | None
    referee_country: str | None
    venue_country: str | None
    group: str | None
    teams: list[TeamManagers]  # home, away
    stats: list[TeamMatchStats]  # home, away
    goals: list[GoalEntry]
    timeline: list[TimelineEntry]
    lineups: list[TeamLineup]
    has_360: bool
    event_count: int
    event_explorer: bool = True  # false when the server turns the raw-event endpoints off
    source: SourceRef


class ShotEntry(BaseModel):
    period: int
    minute: int
    second: int
    team: TeamRef
    player: PlayerRef | None
    x: float
    y: float
    end_x: float | None
    end_y: float | None
    xg: float
    outcome: str
    is_goal: bool
    on_target: bool
    body_part: str | None
    shot_type: str | None
    idx: int  # the event's position in the match (for /events and its 360 frame)
    match_id: int
    freeze_frame: list["FramePlayerRead"] | None = None  # match shots only


class FramePlayerRead(BaseModel):
    """A player's position at the moment of an event (shot freeze frame or 360 frame)."""

    x: float
    y: float
    teammate: bool  # same team as the player performing the event
    keeper: bool
    actor: bool = False
    player: PlayerRef | None = None  # named in shot freeze frames only
    position: str | None = None


class MatchShots(BaseModel):
    match_id: int
    shots: list[ShotEntry]  # excludes penalty shoot-outs
    source: SourceRef


# --------------------------------------------------------------------------- players


class Per90(BaseModel):
    """Rates per 90 minutes played (null below 90 minutes, where they mean little)."""

    goals: float
    assists: float
    xg: float
    npxg: float
    shots: float
    key_passes: float
    tackles_won: float
    interceptions: float
    pressures: float
    ball_recoveries: float
    clearances: float
    aerials_won: float


class PlayerTotals(BaseModel):
    appearances: int
    starts: int
    minutes: int
    goals: int
    penalty_goals: int
    own_goals: int
    assists: int
    shots: int
    shots_on_target: int
    xg: float
    npxg: float
    key_passes: int
    passes: int
    passes_completed: int
    pass_accuracy: float | None  # percentage
    crosses: int
    dribbles: int
    dribbles_completed: int
    tackles: int
    tackles_won: int
    interceptions: int
    yellow_cards: int
    red_cards: int
    through_balls: int
    carries: int
    pressures: int
    ball_recoveries: int
    clearances: int
    blocks: int
    aerials_won: int
    fouls_committed: int
    fouls_won: int
    dispossessed: int
    saves: int
    goals_conceded: int
    per90: Per90 | None


class PlayerSeasonRow(PlayerTotals):
    competition: CompetitionRef
    season: SeasonRef
    team: TeamRef


class PlayerMatchEntry(BaseModel):
    match_id: int
    match_date: date
    competition: CompetitionRef
    season: SeasonRef
    stage: str | None
    team: TeamRef
    opponent: TeamRef
    score: str  # from the player's team's side, e.g. "3-3 (won 4-2 on pens)"
    started: bool
    minutes: int | None
    goals: int
    assists: int
    shots: int
    xg: float


class FootballPlayerSearchResult(BaseModel):
    id: int
    name: str
    full_name: str | None
    country: str | None
    team: str | None
    appearances: int


class FootballPlayerProfile(BaseModel):
    id: int
    name: str
    full_name: str | None
    country: str | None
    teams: list[TeamRef]
    totals: PlayerTotals
    seasons: list[PlayerSeasonRow]
    matches: list[PlayerMatchEntry]  # most recent first
    source: SourceRef


class FootballLeader(PlayerTotals):
    rank: int
    player: PlayerRef
    team: TeamRef  # the team he or she played most minutes for in the selection
    value: float  # the figure the list is sorted by


# --------------------------------------------------------------------------- teams


class TeamSeasonRecord(BaseModel):
    competition: CompetitionRef
    season: SeasonRef
    played: int
    won: int
    drawn: int  # includes matches decided on penalties
    lost: int
    goals_for: int
    goals_against: int
    xg_for: float
    xg_against: float
    shootouts_won: int
    shootouts_lost: int


class FootballTeamProfile(BaseModel):
    team: TeamRef
    gender: str
    records: list[TeamSeasonRecord]
    matches: list[FootballMatchSummary]  # most recent first
    top_scorers: list[FootballLeader]
    top_creators: list[FootballLeader]
    source: SourceRef


# --------------------------------------------------------------------------- seasons


class Standing(BaseModel):
    position: int
    team: TeamRef
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int


class GroupTable(BaseModel):
    name: str  # "Group A", or the stage for a league ("Regular Season")
    stage: str
    standings: list[Standing]


class KnockoutRound(BaseModel):
    stage: str
    matches: list[FootballMatchSummary]


class SeasonOverview(BaseModel):
    competition: CompetitionRead
    season: SeasonRef
    matches: int
    goals: int
    goals_per_match: float | None
    complete: bool
    coverage_note: str | None
    groups: list[GroupTable]  # every table: tournament groups and league stages
    knockout: list[KnockoutRound]
    top_scorers: list[FootballLeader]
    top_assists: list[FootballLeader]
    top_xg: list[FootballLeader]
    source: SourceRef


# --------------------------------------------------------------------------- event explorer


class EventRead(BaseModel):
    idx: int
    period: int
    minute: int
    second: int
    type: str
    team: TeamRef
    player: PlayerRef | None
    position: str | None
    play_pattern: str | None
    x: float | None
    y: float | None
    end_x: float | None
    end_y: float | None
    outcome: str | None
    under_pressure: bool
    duration: float | None
    has_360: bool
    details: dict[str, Any]  # every other field of the StatsBomb event, verbatim


class EventPage(BaseModel):
    items: list[EventRead]
    total: int
    limit: int
    offset: int
    types: dict[str, int]  # event counts by type for the whole match (for filters)


class Frame360Read(BaseModel):
    match_id: int
    idx: int
    event_type: str
    team: TeamRef
    visible_area: list[list[float]]  # polygon points [[x, y], ...]
    players: list[FramePlayerRead]
