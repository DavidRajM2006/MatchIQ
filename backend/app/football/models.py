"""Football tables (StatsBomb Open Data). Prefix `fb_`.

Identity always comes from the source's own ids (competition, season, match, player,
stadium), never from names. Every event belongs to a match and is keyed by its position
in that match's event stream, so the shot and pass detail rows can be bulk-inserted.

Pitch coordinates are StatsBomb's: x 0-120 (own goal -> opponent's goal), y 0-80, always
from the point of view of the team performing the action.
"""

from datetime import date
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

# JSONB on PostgreSQL (compact, queryable), plain JSON elsewhere (SQLite in tests).
Json = JSON().with_variant(JSONB(), "postgresql")


class FootballCompetition(Base):
    __tablename__ = "fb_competition"
    __table_args__ = (UniqueConstraint("data_source_id", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_source.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(100))
    gender: Mapped[str] = mapped_column(String(20))  # male | female
    is_international: Mapped[bool] = mapped_column(Boolean)
    is_youth: Mapped[bool] = mapped_column(Boolean)


class FootballSeason(Base):
    """One edition of a competition (e.g. FIFA World Cup 2022)."""

    __tablename__ = "fb_season"
    __table_args__ = (UniqueConstraint("competition_id", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    competition_id: Mapped[int] = mapped_column(ForeignKey("fb_competition.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(50))

    competition: Mapped[FootballCompetition] = relationship()


class FootballMatch(Base):
    __tablename__ = "fb_match"
    __table_args__ = (
        UniqueConstraint("data_source_id", "external_id"),
        CheckConstraint("home_team_id <> away_team_id", name="different_teams"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_source.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    # The source's last-updated stamp: re-imports skip matches whose stamp is unchanged.
    source_updated: Mapped[str] = mapped_column(String(40))
    season_id: Mapped[int] = mapped_column(ForeignKey("fb_season.id"), index=True)
    match_date: Mapped[date] = mapped_column(Date, index=True)
    kick_off: Mapped[str | None] = mapped_column(String(15))  # local time as given, "HH:MM:SS.sss"
    stage: Mapped[str | None] = mapped_column(String(100))
    match_week: Mapped[int | None] = mapped_column(SmallInteger)
    home_team_id: Mapped[int] = mapped_column(ForeignKey("team.id"), index=True)
    away_team_id: Mapped[int] = mapped_column(ForeignKey("team.id"), index=True)
    home_score: Mapped[int] = mapped_column(SmallInteger)
    away_score: Mapped[int] = mapped_column(SmallInteger)
    # Penalty shoot-out goals (derived from events); null when there was no shoot-out.
    home_penalties: Mapped[int | None] = mapped_column(SmallInteger)
    away_penalties: Mapped[int | None] = mapped_column(SmallInteger)
    venue_id: Mapped[int | None] = mapped_column(ForeignKey("venue.id"))
    referee: Mapped[str | None] = mapped_column(String(200))
    referee_country: Mapped[str | None] = mapped_column(String(100))
    data_version: Mapped[str | None] = mapped_column(String(20))
    shot_fidelity_version: Mapped[str | None] = mapped_column(String(10))
    xy_fidelity_version: Mapped[str | None] = mapped_column(String(10))
    group_name: Mapped[str | None] = mapped_column(String(50))  # "Group A"
    home_formation: Mapped[str | None] = mapped_column(String(10))  # "433", starting XI
    away_formation: Mapped[str | None] = mapped_column(String(10))
    has_360: Mapped[bool] = mapped_column(Boolean, default=False)

    season: Mapped[FootballSeason] = relationship()
    lineups: Mapped[list["FootballLineupPlayer"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class FootballLineupPlayer(Base):
    __tablename__ = "fb_lineup_player"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    jersey_number: Mapped[int | None] = mapped_column(SmallInteger)
    started: Mapped[bool] = mapped_column(Boolean)
    position: Mapped[str | None] = mapped_column(String(50))  # first position played
    # Minutes on the pitch, from the lineup's position spells (null if never came on).
    minutes: Mapped[int | None] = mapped_column(SmallInteger)


class FootballEvent(Base):
    """One on-ball or off-ball action, in the order the source lists them."""

    __tablename__ = "fb_event"
    __table_args__ = (UniqueConstraint("external_id"),)

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    idx: Mapped[int] = mapped_column(Integer, primary_key=True)  # 1-based order within match
    external_id: Mapped[str] = mapped_column(String(40))  # the source's UUID
    period: Mapped[int] = mapped_column(SmallInteger)  # 1, 2; 3, 4 extra time; 5 shoot-out
    minute: Mapped[int] = mapped_column(SmallInteger)
    second: Mapped[int] = mapped_column(SmallInteger)
    type: Mapped[str] = mapped_column(String(40), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id"), index=True)
    possession: Mapped[int] = mapped_column(Integer)
    possession_team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    play_pattern: Mapped[str | None] = mapped_column(String(40))
    x: Mapped[float | None] = mapped_column(Float)
    y: Mapped[float | None] = mapped_column(Float)
    end_x: Mapped[float | None] = mapped_column(Float)
    end_y: Mapped[float | None] = mapped_column(Float)
    outcome: Mapped[str | None] = mapped_column(String(40))
    under_pressure: Mapped[bool] = mapped_column(Boolean, default=False)
    duration: Mapped[float | None] = mapped_column(Float)
    # Every other field of the source event, verbatim (type-specific object such as
    # "pass" or "shot" with its freeze frame, position, timestamp, related events...).
    details: Mapped[dict[str, Any] | None] = mapped_column(Json)


class FootballShot(Base):
    __tablename__ = "fb_shot"
    __table_args__ = (
        ForeignKeyConstraint(
            ["match_id", "idx"], ["fb_event.match_id", "fb_event.idx"], ondelete="CASCADE"
        ),
        CheckConstraint("xg >= 0 AND xg <= 1", name="xg_is_probability"),
    )

    match_id: Mapped[int] = mapped_column(primary_key=True)
    idx: Mapped[int] = mapped_column(primary_key=True)
    xg: Mapped[float] = mapped_column(Float)  # StatsBomb's expected-goals value
    outcome: Mapped[str] = mapped_column(String(40))  # Goal, Saved, Off T, Blocked, ...
    body_part: Mapped[str | None] = mapped_column(String(40))
    technique: Mapped[str | None] = mapped_column(String(40))
    shot_type: Mapped[str | None] = mapped_column(String(40))  # Open Play, Penalty, ...
    end_z: Mapped[float | None] = mapped_column(Float)
    first_time: Mapped[bool] = mapped_column(Boolean, default=False)


class FootballPass(Base):
    __tablename__ = "fb_pass"
    __table_args__ = (
        ForeignKeyConstraint(
            ["match_id", "idx"], ["fb_event.match_id", "fb_event.idx"], ondelete="CASCADE"
        ),
    )

    match_id: Mapped[int] = mapped_column(primary_key=True)
    idx: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int | None] = mapped_column(ForeignKey("person.id"))
    length: Mapped[float | None] = mapped_column(Float)
    height: Mapped[str | None] = mapped_column(String(40))
    pass_type: Mapped[str | None] = mapped_column(String(40))  # Corner, Free Kick, Throw-in...
    body_part: Mapped[str | None] = mapped_column(String(40))
    completed: Mapped[bool] = mapped_column(Boolean)  # no outcome in the source = completed
    is_cross: Mapped[bool] = mapped_column(Boolean, default=False)
    is_shot_assist: Mapped[bool] = mapped_column(Boolean, default=False)
    is_goal_assist: Mapped[bool] = mapped_column(Boolean, default=False)


class FootballPlayerMatch(Base):
    """One row per player per match: the summary every player statistic is read from
    (definitions in app/football/player_stats.py). Rebuilt whenever the match is imported."""

    __tablename__ = "fb_player_match"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"), index=True)
    started: Mapped[bool] = mapped_column(Boolean)
    minutes: Mapped[int | None] = mapped_column(SmallInteger)  # null: did not play
    goals: Mapped[int] = mapped_column(SmallInteger)
    penalty_goals: Mapped[int] = mapped_column(SmallInteger)
    own_goals: Mapped[int] = mapped_column(SmallInteger)
    shots: Mapped[int] = mapped_column(SmallInteger)
    shots_on_target: Mapped[int] = mapped_column(SmallInteger)
    xg: Mapped[float] = mapped_column(Float)
    npxg: Mapped[float] = mapped_column(Float)
    assists: Mapped[int] = mapped_column(SmallInteger)
    key_passes: Mapped[int] = mapped_column(SmallInteger)
    passes: Mapped[int] = mapped_column(SmallInteger)
    passes_completed: Mapped[int] = mapped_column(SmallInteger)
    crosses: Mapped[int] = mapped_column(SmallInteger)
    dribbles: Mapped[int] = mapped_column(SmallInteger)
    dribbles_completed: Mapped[int] = mapped_column(SmallInteger)
    tackles: Mapped[int] = mapped_column(SmallInteger)
    tackles_won: Mapped[int] = mapped_column(SmallInteger)
    interceptions: Mapped[int] = mapped_column(SmallInteger)
    yellow_cards: Mapped[int] = mapped_column(SmallInteger)
    red_cards: Mapped[int] = mapped_column(SmallInteger)
    through_balls: Mapped[int] = mapped_column(SmallInteger, default=0)
    carries: Mapped[int] = mapped_column(SmallInteger, default=0)
    pressures: Mapped[int] = mapped_column(SmallInteger, default=0)
    ball_recoveries: Mapped[int] = mapped_column(SmallInteger, default=0)
    clearances: Mapped[int] = mapped_column(SmallInteger, default=0)
    blocks: Mapped[int] = mapped_column(SmallInteger, default=0)
    aerials_won: Mapped[int] = mapped_column(SmallInteger, default=0)
    fouls_committed: Mapped[int] = mapped_column(SmallInteger, default=0)
    fouls_won: Mapped[int] = mapped_column(SmallInteger, default=0)
    dispossessed: Mapped[int] = mapped_column(SmallInteger, default=0)
    saves: Mapped[int] = mapped_column(SmallInteger, default=0)
    goals_conceded: Mapped[int] = mapped_column(SmallInteger, default=0)


class FootballPositionSpell(Base):
    """Every position a player held in a match, in order (from the lineups)."""

    __tablename__ = "fb_position_spell"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True)
    seq: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    position: Mapped[str] = mapped_column(String(50))
    from_clock: Mapped[str | None] = mapped_column(String(10))  # "MM:SS"
    to_clock: Mapped[str | None] = mapped_column(String(10))
    from_period: Mapped[int | None] = mapped_column(SmallInteger)
    to_period: Mapped[int | None] = mapped_column(SmallInteger)
    start_reason: Mapped[str | None] = mapped_column(String(60))
    end_reason: Mapped[str | None] = mapped_column(String(60))


class FootballCard(Base):
    __tablename__ = "fb_card"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True)
    seq: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    card_type: Mapped[str] = mapped_column(String(30))  # Yellow Card, Second Yellow, Red Card
    reason: Mapped[str | None] = mapped_column(String(60))
    period: Mapped[int | None] = mapped_column(SmallInteger)
    clock: Mapped[str | None] = mapped_column(String(10))  # "MM:SS"


class FootballMatchManager(Base):
    """Managers per team per match. Managers are people (external id "manager-<id>")."""

    __tablename__ = "fb_match_manager"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("fb_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))


class FootballFrame360(Base):
    """StatsBomb 360: the visible players at one event. players: [[x, y, flags], ...] with
    flags = 1 teammate + 2 actor + 4 keeper (compact: a match has ~3,500 frames)."""

    __tablename__ = "fb_frame_360"
    __table_args__ = (
        ForeignKeyConstraint(
            ["match_id", "idx"], ["fb_event.match_id", "fb_event.idx"], ondelete="CASCADE"
        ),
    )

    match_id: Mapped[int] = mapped_column(primary_key=True)
    idx: Mapped[int] = mapped_column(primary_key=True)
    visible_area: Mapped[list[float]] = mapped_column(Json)
    players: Mapped[list[list[float]]] = mapped_column(Json)
