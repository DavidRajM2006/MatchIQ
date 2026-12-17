"""Football API response shapes."""

from datetime import date

from pydantic import BaseModel

from app.shared.schemas import PlayerRef, SourceRef, TeamRef, VenueRef


class SeasonRead(BaseModel):
    id: int
    name: str
    matches: int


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


class GoalEntry(BaseModel):
    period: int
    minute: int
    second: int
    team: TeamRef  # the team the goal counts for
    scorer: PlayerRef | None
    own_goal: bool
    penalty: bool
    xg: float | None  # null for own goals


class LineupEntry(BaseModel):
    player: PlayerRef
    jersey_number: int | None
    position: str | None
    started: bool
    minutes: int | None


class TeamLineup(BaseModel):
    team: TeamRef
    players: list[LineupEntry]  # starters first, then substitutes


class FootballMatchDetail(FootballMatchSummary):
    kick_off: str | None
    referee: str | None
    stats: list[TeamMatchStats]  # home, away
    goals: list[GoalEntry]
    lineups: list[TeamLineup]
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


class MatchShots(BaseModel):
    match_id: int
    shots: list[ShotEntry]  # excludes penalty shoot-outs
    source: SourceRef
