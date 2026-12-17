"""Cricket database queries."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.cricket.models import (
    CricketDelivery,
    CricketInnings,
    CricketMatch,
    CricketMatchPlayer,
    CricketWicket,
    CricketWicketFielder,
)
from app.cricket.scorecard import DeliveryRow, WicketRow
from app.cricket.stats import format_condition
from app.shared.models import DataSource, Person, Team, Venue


@dataclass(frozen=True)
class MatchFilters:
    match_type: str | None = None
    gender: str | None = None
    team_id: int | None = None
    season: str | None = None
    opponent_id: int | None = None  # with team_id: only matches between the two teams
    date_from: date | None = None
    date_to: date | None = None


def list_matches(
    db: Session, f: MatchFilters, limit: int, offset: int
) -> tuple[Sequence[CricketMatch], int]:
    stmt = select(CricketMatch)
    if f.match_type:
        stmt = stmt.where(format_condition(f.match_type))
    if f.gender:
        stmt = stmt.where(CricketMatch.gender == f.gender)
    if f.team_id is not None:
        stmt = stmt.where(
            or_(CricketMatch.team1_id == f.team_id, CricketMatch.team2_id == f.team_id)
        )
    if f.opponent_id is not None:
        stmt = stmt.where(
            or_(CricketMatch.team1_id == f.opponent_id, CricketMatch.team2_id == f.opponent_id)
        )
    if f.season:
        stmt = stmt.where(CricketMatch.season == f.season)
    if f.date_from:
        stmt = stmt.where(CricketMatch.start_date >= f.date_from)
    if f.date_to:
        stmt = stmt.where(CricketMatch.start_date <= f.date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(CricketMatch.start_date.desc(), CricketMatch.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return rows, total


def get_match(db: Session, match_id: int) -> CricketMatch | None:
    return db.get(CricketMatch, match_id)


def teams_by_id(db: Session, ids: set[int]) -> dict[int, Team]:
    if not ids:
        return {}
    # Teams are shared with football: only cricket teams are ever returned here.
    stmt = select(Team).where(Team.id.in_(ids), Team.sport == "cricket")
    return {t.id: t for t in db.scalars(stmt)}


def venues_by_id(db: Session, ids: set[int]) -> dict[int, Venue]:
    if not ids:
        return {}
    return {v.id: v for v in db.scalars(select(Venue).where(Venue.id.in_(ids)))}


def get_source(db: Session, source_id: int) -> DataSource:
    source = db.get(DataSource, source_id)
    if source is None:  # guarded by a foreign key, so this means a broken database
        raise LookupError(f"data_source {source_id} missing")
    return source


def squads(db: Session, match_id: int) -> dict[int, list[tuple[int, str]]]:
    """team_id -> [(person_id, name)] in the order the source lists them."""
    rows = db.execute(
        select(CricketMatchPlayer.team_id, Person.id, Person.name)
        .join(Person, Person.id == CricketMatchPlayer.person_id)
        .where(CricketMatchPlayer.match_id == match_id)
        .order_by(CricketMatchPlayer.team_id, CricketMatchPlayer.list_order)
    ).all()
    out: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for team_id, pid, name in rows:
        out[team_id].append((pid, name))
    return out


def innings_for_match(db: Session, match_id: int) -> Sequence[CricketInnings]:
    return db.scalars(
        select(CricketInnings)
        .where(CricketInnings.match_id == match_id)
        .order_by(CricketInnings.number)
    ).all()


def delivery_rows(db: Session, innings_id: int) -> list[DeliveryRow]:
    """All deliveries of one innings, in order, with names resolved, in two queries."""
    batter, non_striker, bowler = aliased(Person), aliased(Person), aliased(Person)
    d = CricketDelivery
    rows = db.execute(
        select(d, batter.name, non_striker.name, bowler.name)
        .join(batter, batter.id == d.batter_id)
        .join(non_striker, non_striker.id == d.non_striker_id)
        .join(bowler, bowler.id == d.bowler_id)
        .where(d.innings_id == innings_id)
        .order_by(d.over_number, d.ball_in_over)
    ).all()

    out_person = aliased(Person)
    wicket_rows = db.execute(
        select(CricketWicket.id, CricketWicket.delivery_id, CricketWicket.kind, out_person.name)
        .join(out_person, out_person.id == CricketWicket.player_out_id)
        .join(d, d.id == CricketWicket.delivery_id)
        .where(d.innings_id == innings_id)
        .order_by(CricketWicket.id)
    ).all()
    fielders: dict[int, list[str]] = defaultdict(list)
    if wicket_rows:
        for wicket_id, name, is_sub in db.execute(
            select(
                CricketWicketFielder.wicket_id,
                CricketWicketFielder.name,
                CricketWicketFielder.is_substitute,
            )
            .where(CricketWicketFielder.wicket_id.in_([w[0] for w in wicket_rows]))
            .order_by(CricketWicketFielder.id)
        ):
            # Scorecard convention: "sub (Name)" for a named substitute, "sub" if unnamed.
            label = name or "sub"
            if is_sub and name:
                label = f"sub ({name})"
            fielders[wicket_id].append(label)
    wickets: dict[int, list[WicketRow]] = defaultdict(list)
    for wicket_id, delivery_id, kind, out_name in wicket_rows:
        wickets[delivery_id].append(WicketRow(out_name, kind, tuple(fielders[wicket_id])))

    return [
        DeliveryRow(
            over_number=row.over_number,
            batter=b,
            non_striker=ns,
            bowler=bw,
            runs_batter=row.runs_batter,
            runs_total=row.runs_total,
            non_boundary=row.non_boundary,
            wides=row.extras_wides,
            noballs=row.extras_noballs,
            byes=row.extras_byes,
            legbyes=row.extras_legbyes,
            penalty=row.extras_penalty,
            wickets=tuple(wickets[row.id]),
        )
        for row, b, ns, bw in rows
    ]


def list_teams(db: Session, gender: str | None, q: str | None) -> Sequence[Team]:
    stmt = select(Team).where(Team.sport == "cricket").order_by(Team.name, Team.gender)
    if gender:
        stmt = stmt.where(Team.gender == gender)
    if q:
        # Escape LIKE wildcards so user input is matched literally.
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Team.name.ilike(f"%{escaped}%", escape="\\"))
    return db.scalars(stmt.limit(200)).all()


def list_seasons(db: Session, match_type: str | None, gender: str | None) -> list[str]:
    """Distinct seasons that have matches, newest first ("2024" and "2023/24" both sort fine)."""
    stmt = select(CricketMatch.season).distinct()
    if match_type:
        stmt = stmt.where(format_condition(match_type))
    if gender:
        stmt = stmt.where(CricketMatch.gender == gender)
    return list(db.scalars(stmt.order_by(CricketMatch.season.desc())))
