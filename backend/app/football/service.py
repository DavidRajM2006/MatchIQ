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
from typing import Any

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import NotFoundError
from app.football.coverage import season_coverage
from app.football.models import (
    FootballCard,
    FootballCompetition,
    FootballEvent,
    FootballFrame360,
    FootballLineupPlayer,
    FootballMatch,
    FootballMatchManager,
    FootballPass,
    FootballPositionSpell,
    FootballSeason,
    FootballShot,
)
from app.football.models import FootballPlayerMatch as PM
from app.football.schemas import (
    CardRead,
    CompetitionRead,
    CompetitionRef,
    EventPage,
    EventRead,
    FootballMatchDetail,
    FootballMatchSummary,
    Frame360Read,
    FramePlayerRead,
    GoalEntry,
    LineupEntry,
    ManagerRead,
    MatchShots,
    PositionSpellRead,
    SeasonRead,
    SeasonRef,
    ShotEntry,
    TeamLineup,
    TeamManagers,
    TeamMatchStats,
    TimelineEntry,
)
from app.shared.models import DataSource, Person, Team, Venue
from app.shared.schemas import PlayerRef, SourceRef, TeamRef, VenueRef

SHOOTOUT = 5
ON_TARGET = ("Goal", "Saved", "Saved to Post")

E, S, P, M = FootballEvent, FootballShot, FootballPass, FootballMatch


def list_competitions(db: Session) -> list[CompetitionRead]:
    rows = db.execute(
        select(FootballCompetition, FootballSeason)
        .join(FootballSeason, FootballSeason.competition_id == FootballCompetition.id)
        .where(select(M.id).where(M.season_id == FootballSeason.id).exists())
        .order_by(FootballCompetition.name, FootballSeason.name.desc())
    ).all()
    by_season: dict[int, list[tuple[int, int, str | None]]] = defaultdict(list)
    for season_id, home, away, stage in db.execute(
        select(M.season_id, M.home_team_id, M.away_team_id, M.stage)
    ):
        by_season[season_id].append((home, away, stage))
    team_ids = {t for ms in by_season.values() for h, a, _ in ms for t in (h, a)}
    names = (
        {t.id: t.name for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))}
        if team_ids
        else {}
    )
    out: dict[int, CompetitionRead] = {}
    for comp, season in rows:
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
        matches = by_season[season.id]
        entry.seasons.append(
            SeasonRead(
                id=season.id,
                name=season.name,
                matches=len(matches),
                complete=season_coverage(matches, names).complete,
            )
        )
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
    extra_fields = (
        "dribbles_completed",
        "tackles_won",
        "interceptions",
        "clearances",
        "pressures",
        "ball_recoveries",
        "saves",
        "yellow_cards",
        "red_cards",
    )
    extras = {
        row[0]: dict(zip(extra_fields, (int(v or 0) for v in row[1:]), strict=True))
        for row in db.execute(
            select(PM.team_id, *[func.sum(getattr(PM, f)) for f in extra_fields])
            .where(PM.match_id == m.id)
            .group_by(PM.team_id)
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
                **extras.get(team_id, dict.fromkeys(extra_fields, 0)),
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
    spells: dict[int, list[PositionSpellRead]] = defaultdict(list)
    for sp in db.scalars(
        select(FootballPositionSpell)
        .where(FootballPositionSpell.match_id == m.id)
        .order_by(FootballPositionSpell.person_id, FootballPositionSpell.seq)
    ):
        spells[sp.person_id].append(
            PositionSpellRead(
                position=sp.position,
                from_clock=sp.from_clock,
                to_clock=sp.to_clock,
                from_period=sp.from_period,
                to_period=sp.to_period,
                start_reason=sp.start_reason,
                end_reason=sp.end_reason,
            )
        )
    cards: dict[int, list[CardRead]] = defaultdict(list)
    for c in db.scalars(
        select(FootballCard)
        .where(FootballCard.match_id == m.id)
        .order_by(FootballCard.person_id, FootballCard.seq)
    ):
        cards[c.person_id].append(
            CardRead(card_type=c.card_type, reason=c.reason, period=c.period, clock=c.clock)
        )
    by_team: dict[int, list[LineupEntry]] = defaultdict(list)
    for lp, name in rows:
        by_team[lp.team_id].append(
            LineupEntry(
                player=PlayerRef(id=lp.person_id, name=name),
                jersey_number=lp.jersey_number,
                position=lp.position,
                started=lp.started,
                minutes=lp.minutes,
                positions=spells.get(lp.person_id, []),
                cards=cards.get(lp.person_id, []),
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
    goals = _goals(db, m, teams)
    venue = db.get(Venue, m.venue_id) if m.venue_id else None
    return FootballMatchDetail(
        **summary.model_dump(),
        kick_off=m.kick_off,
        referee=m.referee,
        referee_country=m.referee_country,
        venue_country=venue.country if venue else None,
        group=m.group_name,
        teams=_managers(db, m, teams),
        stats=_team_stats(db, m, teams),
        goals=goals,
        timeline=_timeline(db, m, teams, goals),
        lineups=_lineups(db, m, teams),
        has_360=m.has_360,
        event_count=db.scalar(select(func.count()).select_from(E).where(E.match_id == m.id)) or 0,
        source=_source(db, m.data_source_id),
    )


def _managers(db: Session, m: FootballMatch, teams: dict[int, Team]) -> list[TeamManagers]:
    by_team: dict[int, list[ManagerRead]] = defaultdict(list)
    for mm, person in db.execute(
        select(FootballMatchManager, Person)
        .join(Person, Person.id == FootballMatchManager.person_id)
        .where(FootballMatchManager.match_id == m.id)
        .order_by(Person.name)
    ).all():
        by_team[mm.team_id].append(
            ManagerRead(
                id=person.id, name=person.name, full_name=person.full_name, country=person.country
            )
        )
    formations = {m.home_team_id: m.home_formation, m.away_team_id: m.away_formation}
    return [
        TeamManagers(
            team=TeamRef(id=t, name=teams[t].name),
            formation=formations[t],
            managers=by_team.get(t, []),
        )
        for t in (m.home_team_id, m.away_team_id)
    ]


def _people_by_external(db: Session, source_id: int, external_ids: set[str]) -> dict[str, Person]:
    if not external_ids:
        return {}
    return {
        p.external_id: p
        for p in db.scalars(
            select(Person).where(
                Person.data_source_id == source_id, Person.external_id.in_(external_ids)
            )
        )
    }


def _clock(text: str | None) -> tuple[int, int]:
    """ "86:24" -> (86, 24); anything unexpected -> (0, 0)."""
    try:
        minute, second = (text or "").split(":")[:2]
        return int(minute), int(float(second))
    except ValueError:
        return 0, 0


def _timeline(
    db: Session, m: FootballMatch, teams: dict[int, Team], goals: list[GoalEntry]
) -> list[TimelineEntry]:
    out = [
        TimelineEntry(
            period=g.period,
            minute=g.minute,
            second=g.second,
            kind="own_goal" if g.own_goal else "penalty_goal" if g.penalty else "goal",
            team=g.team,
            player=g.scorer,
            other=None,
            detail=None,
        )
        for g in goals
    ]
    kinds = {"Yellow Card": "yellow_card", "Second Yellow": "second_yellow", "Red Card": "red_card"}
    for c, name in db.execute(
        select(FootballCard, Person.name)
        .join(Person, Person.id == FootballCard.person_id)
        .where(FootballCard.match_id == m.id, FootballCard.period != SHOOTOUT)
    ).all():
        minute, second = _clock(c.clock)
        out.append(
            TimelineEntry(
                period=c.period or 1,
                minute=minute,
                second=second,
                kind=kinds.get(c.card_type, "yellow_card"),
                team=TeamRef(id=c.team_id, name=teams[c.team_id].name),
                player=PlayerRef(id=c.person_id, name=name),
                other=None,
                detail=c.reason,
            )
        )
    subs = db.execute(
        select(E, Person.name)
        .outerjoin(Person, Person.id == E.person_id)
        .where(E.match_id == m.id, E.type == "Substitution")
    ).all()
    replacement_ids = {
        str(r["id"])
        for e, _ in subs
        if isinstance(r := (e.details or {}).get("substitution", {}).get("replacement"), dict)
        and "id" in r
    }
    people = _people_by_external(db, m.data_source_id, replacement_ids)
    for e, name in subs:
        sub = (e.details or {}).get("substitution", {})
        on = people.get(str((sub.get("replacement") or {}).get("id")))
        out.append(
            TimelineEntry(
                period=e.period,
                minute=e.minute,
                second=e.second,
                kind="sub",
                team=TeamRef(id=e.team_id, name=teams[e.team_id].name),
                player=PlayerRef(id=e.person_id, name=name) if e.person_id and name else None,
                other=PlayerRef(id=on.id, name=on.name) if on else None,
                detail=(sub.get("outcome") or {}).get("name"),
            )
        )
    out.sort(key=lambda t: (t.period, t.minute, t.second))
    return out


EVENT_PAGE_MAX = 500


def match_events(
    db: Session,
    match_id: int,
    *,
    types: list[str],
    team_id: int | None,
    player_id: int | None,
    period: int | None,
    limit: int,
    offset: int,
) -> EventPage:
    """Every event of a match with all of its StatsBomb fields, filterable and paged."""
    m = _get_match(db, match_id)
    teams = {
        t.id: t
        for t in db.scalars(select(Team).where(Team.id.in_([m.home_team_id, m.away_team_id])))
    }
    conds: list[Any] = [E.match_id == m.id]
    if types:
        conds.append(E.type.in_(types))
    if team_id is not None:
        conds.append(E.team_id == team_id)
    if player_id is not None:
        conds.append(E.person_id == player_id)
    if period is not None:
        conds.append(E.period == period)
    total = db.scalar(select(func.count()).select_from(E).where(*conds)) or 0
    framed = (
        select(FootballFrame360.idx)
        .where(FootballFrame360.match_id == E.match_id, FootballFrame360.idx == E.idx)
        .exists()
    )
    rows = db.execute(
        select(E, Person.name, framed.label("has_360"))
        .outerjoin(Person, Person.id == E.person_id)
        .where(*conds)
        .order_by(E.idx)
        .limit(limit)
        .offset(offset)
    ).all()
    items = []
    for e, name, has_360 in rows:
        details = dict(e.details or {})
        position = details.get("position")
        items.append(
            EventRead(
                idx=e.idx,
                period=e.period,
                minute=e.minute,
                second=e.second,
                type=e.type,
                team=TeamRef(id=e.team_id, name=teams[e.team_id].name)
                if e.team_id in teams
                else TeamRef(id=e.team_id, name=""),
                player=PlayerRef(id=e.person_id, name=name) if e.person_id and name else None,
                position=position.get("name") if isinstance(position, dict) else None,
                play_pattern=e.play_pattern,
                x=e.x,
                y=e.y,
                end_x=e.end_x,
                end_y=e.end_y,
                outcome=e.outcome,
                under_pressure=e.under_pressure,
                duration=e.duration,
                has_360=bool(has_360),
                details=details,
            )
        )
    counts = {
        t: n
        for t, n in db.execute(
            select(E.type, func.count()).where(E.match_id == m.id).group_by(E.type)
        ).all()
    }
    return EventPage(items=items, total=total, limit=limit, offset=offset, types=counts)


def event_frame(db: Session, match_id: int, idx: int) -> Frame360Read:
    m = _get_match(db, match_id)
    row = db.execute(
        select(FootballFrame360, E.type, E.team_id)
        .join(E, and_(E.match_id == FootballFrame360.match_id, E.idx == FootballFrame360.idx))
        .where(FootballFrame360.match_id == m.id, FootballFrame360.idx == idx)
    ).one_or_none()
    if row is None:
        raise NotFoundError(f"No 360 frame for event {idx} of match {match_id}")
    frame, type_, team_id = row
    team = db.get(Team, team_id)
    area = frame.visible_area
    return Frame360Read(
        match_id=m.id,
        idx=idx,
        event_type=type_,
        team=TeamRef(id=team_id, name=team.name if team else ""),
        visible_area=[[area[i], area[i + 1]] for i in range(0, len(area) - 1, 2)],
        players=[
            FramePlayerRead(
                x=p[0],
                y=p[1],
                teammate=bool(int(p[2]) & 1),
                actor=bool(int(p[2]) & 2),
                keeper=bool(int(p[2]) & 4),
            )
            for p in frame.players
        ],
    )


def _freeze_frame(
    details: dict[str, Any] | None, people: dict[str, Person]
) -> list[FramePlayerRead] | None:
    frame = ((details or {}).get("shot") or {}).get("freeze_frame")
    if not isinstance(frame, list):
        return None
    out = []
    for f in frame:
        loc = f.get("location") or []
        if len(loc) < 2:
            continue
        pid = str((f.get("player") or {}).get("id"))
        person = people.get(pid)
        position = (f.get("position") or {}).get("name")
        out.append(
            FramePlayerRead(
                x=loc[0],
                y=loc[1],
                teammate=bool(f.get("teammate")),
                keeper=position == "Goalkeeper",
                player=PlayerRef(id=person.id, name=person.name) if person else None,
                position=position,
            )
        )
    return out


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
    frame_ids = {
        str((f.get("player") or {}).get("id"))
        for e, _, _ in rows
        for f in ((e.details or {}).get("shot") or {}).get("freeze_frame") or []
    }
    people = _people_by_external(db, m.data_source_id, frame_ids)
    shots = [
        ShotEntry(
            idx=e.idx,
            match_id=e.match_id,
            freeze_frame=_freeze_frame(e.details, people),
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
            idx=e.idx,
            match_id=e.match_id,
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
