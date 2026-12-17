"""Cricket tables. Ball-by-ball facts are stored once (cr_delivery); scorecards and career
stats are *derived* from them, never stored as separate copies that could disagree.

    cr_match 1──* cr_match_player *──1 person
    cr_match 1──* cr_innings 1──* cr_delivery 1──* cr_wicket 1──* cr_wicket_fielder
"""

from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

# Every dismissal type Cricsheet documents. An unknown kind makes the import fail loudly
# rather than guessing whether the bowler should be credited.
WICKET_KINDS = (
    "bowled",
    "caught",
    "caught and bowled",
    "lbw",
    "stumped",
    "hit wicket",
    "run out",
    "retired hurt",
    "retired not out",
    "retired out",
    "obstructing the field",
    "hit the ball twice",
    "handled the ball",
    "timed out",
)
# Dismissals credited to the bowler in bowling figures.
BOWLER_WICKET_KINDS = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)
# Batter leaves but the team does not lose a wicket.
NOT_A_TEAM_WICKET = frozenset({"retired hurt", "retired not out"})

_kinds_sql = ", ".join(f"'{k}'" for k in WICKET_KINDS)


class CricketMatch(Base):
    __tablename__ = "cr_match"
    __table_args__ = (
        UniqueConstraint("data_source_id", "external_id"),
        CheckConstraint("toss_decision IN ('bat', 'field')", name="toss_decision"),
        CheckConstraint("team1_id <> team2_id", name="distinct_teams"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_source.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    source_revision: Mapped[int] = mapped_column(Integer)

    match_type: Mapped[str] = mapped_column(String(10), index=True)  # Test, ODI, T20, IT20...
    gender: Mapped[str] = mapped_column(String(20))
    team_type: Mapped[str] = mapped_column(String(20))  # international | club
    season: Mapped[str] = mapped_column(String(20), index=True)
    start_date: Mapped[date] = mapped_column(Date, index=True)
    end_date: Mapped[date] = mapped_column(Date)
    event_name: Mapped[str | None] = mapped_column(String(300))
    event_match_number: Mapped[int | None] = mapped_column(Integer)
    venue_id: Mapped[int | None] = mapped_column(ForeignKey("venue.id"), index=True)
    balls_per_over: Mapped[int] = mapped_column(SmallInteger)
    scheduled_overs: Mapped[int | None] = mapped_column(SmallInteger)

    team1_id: Mapped[int] = mapped_column(ForeignKey("team.id"), index=True)
    team2_id: Mapped[int] = mapped_column(ForeignKey("team.id"), index=True)
    toss_winner_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    toss_decision: Mapped[str] = mapped_column(String(10))

    # Outcome: either a winner (+ margin) or a result such as draw / tie / no result.
    winner_id: Mapped[int | None] = mapped_column(ForeignKey("team.id"))
    result: Mapped[str | None] = mapped_column(String(20))
    win_by_runs: Mapped[int | None] = mapped_column(Integer)
    win_by_wickets: Mapped[int | None] = mapped_column(SmallInteger)
    win_by_innings: Mapped[bool] = mapped_column(Boolean, default=False)
    method: Mapped[str | None] = mapped_column(String(50))  # e.g. D/L
    super_over_winner_id: Mapped[int | None] = mapped_column(ForeignKey("team.id"))

    players: Mapped[list["CricketMatchPlayer"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )
    innings: Mapped[list["CricketInnings"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="CricketInnings.number"
    )


class CricketMatchPlayer(Base):
    """Who was named in each team for a match (includes players who did not bat or bowl)."""

    __tablename__ = "cr_match_player"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("cr_match.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    list_order: Mapped[int] = mapped_column(SmallInteger)


class CricketInnings(Base):
    __tablename__ = "cr_innings"
    __table_args__ = (UniqueConstraint("match_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("cr_match.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(SmallInteger)  # 1-based, in playing order
    batting_team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    is_super_over: Mapped[bool] = mapped_column(Boolean, default=False)
    declared: Mapped[bool] = mapped_column(Boolean, default=False)
    forfeited: Mapped[bool] = mapped_column(Boolean, default=False)
    target_runs: Mapped[int | None] = mapped_column(Integer)
    target_overs: Mapped[float | None]
    penalty_runs_pre: Mapped[int] = mapped_column(SmallInteger, default=0)
    penalty_runs_post: Mapped[int] = mapped_column(SmallInteger, default=0)

    deliveries: Mapped[list["CricketDelivery"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="(CricketDelivery.over_number, CricketDelivery.ball_in_over)",
    )


class CricketDelivery(Base):
    """One ball bowled, including wides and no-balls (which are not legal deliveries)."""

    __tablename__ = "cr_delivery"
    __table_args__ = (
        UniqueConstraint("innings_id", "over_number", "ball_in_over"),
        CheckConstraint(
            "runs_total = runs_batter + extras_wides + extras_noballs + extras_byes"
            " + extras_legbyes + extras_penalty",
            name="runs_add_up",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    innings_id: Mapped[int] = mapped_column(ForeignKey("cr_innings.id", ondelete="CASCADE"))
    over_number: Mapped[int] = mapped_column(SmallInteger)  # 0-based, as in the source
    ball_in_over: Mapped[int] = mapped_column(SmallInteger)  # 1-based sequence incl. extras
    batter_id: Mapped[int] = mapped_column(ForeignKey("person.id"), index=True)
    non_striker_id: Mapped[int] = mapped_column(ForeignKey("person.id"), index=True)
    bowler_id: Mapped[int] = mapped_column(ForeignKey("person.id"), index=True)
    runs_batter: Mapped[int] = mapped_column(SmallInteger)
    runs_total: Mapped[int] = mapped_column(SmallInteger)
    non_boundary: Mapped[bool] = mapped_column(Boolean, default=False)  # e.g. an all-run four
    extras_wides: Mapped[int] = mapped_column(SmallInteger, default=0)
    extras_noballs: Mapped[int] = mapped_column(SmallInteger, default=0)
    extras_byes: Mapped[int] = mapped_column(SmallInteger, default=0)
    extras_legbyes: Mapped[int] = mapped_column(SmallInteger, default=0)
    extras_penalty: Mapped[int] = mapped_column(SmallInteger, default=0)

    wickets: Mapped[list["CricketWicket"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class CricketWicket(Base):
    __tablename__ = "cr_wicket"
    __table_args__ = (CheckConstraint(f"kind IN ({_kinds_sql})", name="kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    delivery_id: Mapped[int] = mapped_column(
        ForeignKey("cr_delivery.id", ondelete="CASCADE"), index=True
    )
    player_out_id: Mapped[int] = mapped_column(ForeignKey("person.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))

    fielders: Mapped[list["CricketWicketFielder"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class CricketWicketFielder(Base):
    __tablename__ = "cr_wicket_fielder"

    id: Mapped[int] = mapped_column(primary_key=True)
    wicket_id: Mapped[int] = mapped_column(
        ForeignKey("cr_wicket.id", ondelete="CASCADE"), index=True
    )
    # Null when the source names a fielder it has no registry id for (rare, e.g. some subs).
    person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id"), index=True)
    # Null when an unidentified substitute took the catch (shown as "sub").
    name: Mapped[str | None] = mapped_column(String(200))
    is_substitute: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------- summary tables
# Derived from cr_delivery by app.cricket.stats.refresh_match_stats() whenever a match is
# imported, so career statistics and leaderboards don't re-scan millions of deliveries per
# request. They hold no information of their own: they can always be rebuilt
# (`python -m app.cricket.ingest --rebuild-stats`).


class CricketBattingInnings(Base):
    """One row per batter per innings in which they batted."""

    __tablename__ = "cr_batting_innings"

    innings_id: Mapped[int] = mapped_column(
        ForeignKey("cr_innings.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("cr_match.id", ondelete="CASCADE"), index=True)
    runs: Mapped[int] = mapped_column(SmallInteger)
    balls: Mapped[int] = mapped_column(SmallInteger)
    fours: Mapped[int] = mapped_column(SmallInteger)
    sixes: Mapped[int] = mapped_column(SmallInteger)
    dismissed: Mapped[bool] = mapped_column(Boolean)


class CricketBowlingInnings(Base):
    """One row per bowler per innings in which they bowled."""

    __tablename__ = "cr_bowling_innings"

    innings_id: Mapped[int] = mapped_column(
        ForeignKey("cr_innings.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"), primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("cr_match.id", ondelete="CASCADE"), index=True)
    balls: Mapped[int] = mapped_column(SmallInteger)  # legal deliveries
    runs: Mapped[int] = mapped_column(SmallInteger)  # conceded
    wickets: Mapped[int] = mapped_column(SmallInteger)
    maidens: Mapped[int] = mapped_column(SmallInteger)
    wides: Mapped[int] = mapped_column(SmallInteger)
    noballs: Mapped[int] = mapped_column(SmallInteger)
