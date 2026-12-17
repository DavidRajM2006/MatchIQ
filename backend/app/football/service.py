"""Football queries and response building.

Definitions (also in docs/football-statistics.md):
- Statistics exclude penalty shoot-outs (period 5).
- Shots on target: Goal, Saved, Saved to Post.
- xG: StatsBomb's expected-goals value of each shot, summed.
- Possession: each side's share of passes attempted (a common approximation).
- Corners: passes of type Corner. Fouls: Foul Committed events.
"""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import NotFoundError
from app.football.models import (
    FootballCompetition,
    FootballEvent,
    FootballLineupPlayer,
    FootballMatch,
    FootballPass,
    FootballSeason,
    FootballShot,
)
from app.football.models import FootballPlayerMatch as PM
from app.football.schemas import (
    CompetitionRead,
    CompetitionRef,
    FootballMatchDetail,
    FootballMatchSummary,
    GoalEntry,
    LineupEntry,
    MatchShots,
    SeasonRead,
    SeasonRef,
    ShotEntry,
    TeamLineup,
    TeamMatchStats,
)
from app.shared.models import DataSource, Person, Team, Venue
from app.shared.schemas import PlayerRef, SourceRef, TeamRef, VenueRef

SHOOTOUT = 5
ON_TARGET = ("Goal", "Saved", "Saved to Post")

E, S, P, M = FootballEvent, FootballShot, FootballPass, FootballMatch


def list_competitions(db: Session) -> list[CompetitionRead]:
    rows = db.execute(
        select(FootballCompetition, FootballSeason, func.count(M.id))
        .join(FootballSeason, FootballSeason.competition_id == FootballCompetition.id)
        .join(M, M.season_id == FootballSeason.id)
        .group_by(FootballCompetition.id, FootballSeason.id)
        .order_by(FootballCompetition.name, FootballSeason.name.desc())
    ).all()
    out: dict[int, CompetitionRead] = {}
    for comp, season, n in rows:
        entry = out.setdefault(
            comp.id,
            CompetitionRead(
                id=comp.id,
                name=comp.name,
                country=comp.country,
                gender=comp.gender,
                is_international=comp.is_international,
                seasons=[],
            ),
        )
        entry.seasons.append(SeasonRead(id=season.id, name=season.name, matches=n))
    return list(out.values())


@dataclass(frozen=True)
class MatchFilters:
    competition_id: int | None = None
    season_id: int | None = None
    team_id: int | None = None
    gender: str | None = None


def _filtered(f: MatchFilters) -> Select[FootballMatch]:
    stmt = select(M).join(FootballSeason, FootballSeason.id == M.season_id)
    if f.season_id is not None:
        stmt = stmt.where(M.season_id == f.season_id)
    if f.competition_id is not None:
        stmt = stmt.where(FootballSeason.competition_id == f.competition_id)
    if f.team_id is not None:
        stmt = stmt.where(or_(M.home_team_id == f.team_id, M.away_team_id == f.team_id))
    if f.gender:
        stmt = stmt.join(
            FootballCompetition, FootballCompetition.id == FootballSeason.competition_id
        ).where(FootballCompetition.gender == f.gender)
    return stmt


def _summary_text(m: FootballMatch, home: str, away: str) -> str:
    text = f"{home} {m.home_score}-{m.away_score} {away}"
    if m.home_penalties is not None and m.away_penalties is not None:
        winner = home if m.home_penalties > m.away_penalties else away
        hi, lo = max(m.home_penalties, m.away_penalties), min(m.home_penalties, m.away_penalties)
        text += f" ({winner} won {hi}-{lo} on penalties)"
    return text


def _summaries(db: Session, matches: list[FootballMatch]) -> list[FootballMatchSummary]:
    team_ids = {t for m in matches for t in (m.home_team_id, m.away_team_id)}
    teams = (
        {t.id: t for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))} if team_ids else {}
    )
    venue_ids = {m.venue_id for m in matches if m.venue_id}
    venues = (
        {v.id: v for v in db.scalars(select(Venue).where(Venue.id.in_(venue_ids)))}
        if venue_ids
        else {}
    )
    out = []
    for m in matches:
        home, away = teams[m.home_team_id], teams[m.away_team_id]
        v = venues.get(m.venue_id) if m.venue_id else None
        out.append(
            FootballMatchSummary(
                id=m.id,
                match_date=m.match_date,
                competition=CompetitionRef(
                    id=m.season.competition.id, name=m.season.competition.name
                ),
                season=SeasonRef(id=m.season.id, name=m.season.name),
                stage=m.stage,
                home_team=TeamRef(id=home.id, name=home.name),
                away_team=TeamRef(id=away.id, name=away.name),
                home_score=m.home_score,
                away_score=m.away_score,
                home_penalties=m.home_penalties,
                away_penalties=m.away_penalties,
                venue=VenueRef(id=v.id, name=v.name, city=v.city) if v else None,
                summary=_summary_text(m, home.name, away.name),
            )
        )
    return out


def list_matches(
    db: Session, f: MatchFilters, limit: int, offset: int
) -> tuple[list[FootballMatchSummary], int]:
    stmt = _filtered(f)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(M.match_date.desc(), M.id.desc()).limit(limit).offset(offset)
    ).all()
    return _summaries(db, list(rows)), total


def _get_match(db: Session, match_id: int) -> FootballMatch:
    m = db.get(M, match_id)
    if m is None:
        raise NotFoundError(f"Football match {match_id} not found")
    return m


def _source(db: Session, source_id: int) -> SourceRef:
    s = db.get(DataSource, source_id)
    if s is None:  # pragma: no cover - guarded by a foreign key
        raise NotFoundError("Data source not found")
    return SourceRef(slug=s.slug, name=s.name, kind=s.kind, attribution=s.attribution)


def _team_stats(db: Session, m: FootballMatch, teams: dict[int, Team]) -> list[TeamMatchStats]:
    not_shootout = E.period != SHOOTOUT
    shots = {
        team_id: (n, on_target, xg)
        for team_id, n, on_target, xg in db.execute(
            select(
                E.team_id,
                func.count(),
                func.sum(case((S.outcome.in_(ON_TARGET), 1), else_=0)),
                func.sum(S.xg),
            )
            .join(S, and_(S.match_id == E.match_id, S.idx == E.idx))
            .where(E.match_id == m.id, not_shootout)
            .group_by(E.team_id)
        )
    }
    passes = {
        team_id: (n, done, corners)
        for team_id, n, done, corners in db.execute(
            select(
                E.team_id,
                func.count(),
                func.sum(case((P.completed, 1), else_=0)),
                # "pass" here is a football pass, not a password:
                func.sum(case((P.pass_type == "Corner", 1), else_=0)),  # noqa: S105
            )
            .join(P, and_(P.match_id == E.match_id, P.idx == E.idx))
            .where(E.match_id == m.id, not_shootout)
            .group_by(E.team_id)
        )
    }
    fouls = {
        team_id: n
        for team_id, n in db.execute(
            select(E.team_id, func.count())
            .where(E.match_id == m.id, E.type == "Foul Committed", not_shootout)
            .group_by(E.team_id)
        )
    }
    all_passes = sum(p[0] for p in passes.values())
    out = []
    for team_id, goals in ((m.home_team_id, m.home_score), (m.away_team_id, m.away_score)):
        n_shots, on_target, xg = shots.get(team_id, (0, 0, 0.0))
        n_pass, done, corners = passes.get(team_id, (0, 0, 0))
        out.append(
            TeamMatchStats(
                team=TeamRef(id=team_id, name=teams[team_id].name),
                goals=goals,
                xg=round(float(xg or 0), 2),
                shots=n_shots,
                shots_on_target=int(on_target or 0),
                passes=n_pass,
                passes_completed=int(done or 0),
                pass_accuracy=round(done * 100 / n_pass, 1) if n_pass else None,
                possession=round(n_pass * 100 / all_passes, 1) if all_passes else None,
                corners=int(corners or 0),
                fouls=int(fouls.get(team_id, 0)),
            )
        )
    return out


def _goals(db: Session, m: FootballMatch, teams: dict[int, Team]) -> list[GoalEntry]:
    other = {m.home_team_id: m.away_team_id, m.away_team_id: m.home_team_id}
    rows = db.execute(
        select(
            E.period,
            E.minute,
            E.second,
            E.idx,
            E.type,
            E.team_id,
            Person.id,
            Person.name,
            S.xg,
            S.shot_type,
        )
        .outerjoin(S, and_(S.match_id == E.match_id, S.idx == E.idx))
        .outerjoin(Person, Person.id == E.person_id)
        .where(
            E.match_id == m.id,
            E.period != SHOOTOUT,
            or_(and_(E.type == "Shot", S.outcome == "Goal"), E.type == "Own Goal Against"),
        )
        .order_by(E.idx)
    ).all()
    out = []
    for period, minute, second, _idx, type_, team_id, pid, pname, xg, shot_type in rows:
        own = type_ == "Own Goal Against"
        counts_for = other[team_id] if own else team_id
        out.append(
            GoalEntry(
                period=period,
                minute=minute,
                second=second,
                team=TeamRef(id=counts_for, name=teams[counts_for].name),
                scorer=PlayerRef(id=pid, name=pname) if pid else None,
                own_goal=own,
                penalty=shot_type == "Penalty",
                xg=None if own else round(float(xg), 2),
            )
        )
    return out


def _lineups(db: Session, m: FootballMatch, teams: dict[int, Team]) -> list[TeamLineup]:
    L = FootballLineupPlayer
    rows = db.execute(
        select(L, Person.name)
        .join(Person, Person.id == L.person_id)
        .where(L.match_id == m.id)
        .order_by(L.started.desc(), L.minutes.desc().nulls_last(), L.jersey_number)
    ).all()
    by_team: dict[int, list[LineupEntry]] = defaultdict(list)
    for lp, name in rows:
        by_team[lp.team_id].append(
            LineupEntry(
                player=PlayerRef(id=lp.person_id, name=name),
                jersey_number=lp.jersey_number,
                position=lp.position,
                started=lp.started,
                minutes=lp.minutes,
            )
        )
    return [
        TeamLineup(team=TeamRef(id=t, name=teams[t].name), players=by_team.get(t, []))
        for t in (m.home_team_id, m.away_team_id)
    ]


def match_detail(db: Session, match_id: int) -> FootballMatchDetail:
    m = _get_match(db, match_id)
    [summary] = _summaries(db, [m])
    teams = {
        t.id: t
        for t in db.scalars(select(Team).where(Team.id.in_([m.home_team_id, m.away_team_id])))
    }
    return FootballMatchDetail(
        **summary.model_dump(),
        kick_off=m.kick_off,
        referee=m.referee,
        stats=_team_stats(db, m, teams),
        goals=_goals(db, m, teams),
        lineups=_lineups(db, m, teams),
        source=_source(db, m.data_source_id),
    )


def match_shots(db: Session, match_id: int) -> MatchShots:
    m = _get_match(db, match_id)
    teams = {
        t.id: t
        for t in db.scalars(select(Team).where(Team.id.in_([m.home_team_id, m.away_team_id])))
    }
    shooter = aliased(Person)
    rows = db.execute(
        select(E, S, shooter.name)
        .join(S, and_(S.match_id == E.match_id, S.idx == E.idx))
        .outerjoin(shooter, shooter.id == E.person_id)
        .where(E.match_id == m.id, E.period != SHOOTOUT, E.x.is_not(None))
        .order_by(E.idx)
    ).all()
    shots = [
        ShotEntry(
            period=e.period,
            minute=e.minute,
            second=e.second,
            team=TeamRef(id=e.team_id, name=teams[e.team_id].name),
            player=PlayerRef(id=e.person_id, name=name) if e.person_id else None,
            x=e.x,
            y=e.y,
            end_x=e.end_x,
            end_y=e.end_y,
            xg=round(s.xg, 3),
            outcome=s.outcome,
            is_goal=s.outcome == "Goal",
            on_target=s.outcome in ON_TARGET,
            body_part=s.body_part,
            shot_type=s.shot_type,
        )
        for e, s, name in rows
    ]
    return MatchShots(match_id=m.id, shots=shots, source=_source(db, m.data_source_id))


def player_shots(
    db: Session, player_id: int, season_id: int | None, competition_id: int | None
) -> list[ShotEntry]:
    # People are shared with cricket: only someone with a football lineup entry counts.
    if db.scalar(select(PM.person_id).where(PM.person_id == player_id).limit(1)) is None:
        raise NotFoundError(f"Football player {player_id} not found")
    stmt = (
        select(E, S, M)
        .join(S, and_(S.match_id == E.match_id, S.idx == E.idx))
        .join(M, M.id == E.match_id)
        .join(FootballSeason, FootballSeason.id == M.season_id)
        .where(E.person_id == player_id, E.period != SHOOTOUT, E.x.is_not(None))
        .order_by(M.match_date, E.idx)
    )
    if season_id is not None:
        stmt = stmt.where(M.season_id == season_id)
    if competition_id is not None:
        stmt = stmt.where(FootballSeason.competition_id == competition_id)
    rows = db.execute(stmt).all()
    team_ids = {e.team_id for e, _, _ in rows}
    teams = (
        {t.id: t.name for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))}
        if team_ids
        else {}
    )
    person = db.get(Person, player_id)
    return [
        ShotEntry(
            period=e.period,
            minute=e.minute,
            second=e.second,
            team=TeamRef(id=e.team_id, name=teams[e.team_id]),
            player=PlayerRef(id=player_id, name=person.name) if person else None,
            x=e.x,
            y=e.y,
            end_x=e.end_x,
            end_y=e.end_y,
            xg=round(s.xg, 3),
            outcome=s.outcome,
            is_goal=s.outcome == "Goal",
            on_target=s.outcome in ON_TARGET,
            body_part=s.body_part,
            shot_type=s.shot_type,
        )
        for e, s, _m in rows
    ]


def list_teams(db: Session, gender: str | None, q: str | None) -> list[Team]:
    stmt = select(Team).where(Team.sport == "football").order_by(Team.name)
    if gender:
        stmt = stmt.where(Team.gender == gender)
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Team.name.ilike(f"%{escaped}%", escape="\\"))
    return list(db.scalars(stmt.limit(200)))
