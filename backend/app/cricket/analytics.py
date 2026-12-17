"""Service functions for player profiles, leaderboards, head-to-head and match progression."""

from collections import defaultdict
from typing import Any

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.cricket import repository as repo
from app.cricket import stats
from app.cricket.models import (
    NOT_A_TEAM_WICKET,
    CricketDelivery,
    CricketInnings,
    CricketMatch,
    CricketMatchPlayer,
    CricketWicket,
)
from app.cricket.schemas import (
    BattingCareer,
    BattingInningsEntry,
    BattingLeader,
    BowlingCareer,
    BowlingInningsEntry,
    BowlingLeader,
    FieldingCareer,
    HeadToHead,
    InningsProgression,
    InningsTotal,
    MatchProgression,
    OpponentRecord,
    OverPoint,
    PlayerInnings,
    PlayerProfile,
    PlayerRef,
    PlayerSearchResult,
    SourceRef,
    TeamCount,
    TeamProfile,
    TeamRead,
    TeamRecord,
    TeamRef,
    VenueListItem,
    VenueProfile,
    VenueRecord,
    VenueRef,
)
from app.shared.models import Person, PersonAlias, Team, Venue

MP, M = CricketMatchPlayer, CricketMatch


def _escape_like(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _team_refs(db: Session, ids: set[int]) -> dict[int, TeamRef]:
    return {i: TeamRef(id=t.id, name=t.name) for i, t in repo.teams_by_id(db, ids).items()}


def _overs(balls: int, bpo: int) -> str:
    return f"{balls // bpo}.{balls % bpo}"


# --------------------------------------------------------------------------- players


def search_players(db: Session, q: str, limit: int) -> list[PlayerSearchResult]:
    """Players whose name, unique name or any alternative name contains `q`, most-capped first."""
    pattern = f"%{_escape_like(q)}%"
    alias_match = select(PersonAlias.person_id).where(PersonAlias.alias.ilike(pattern, escape="\\"))
    rows = db.execute(
        select(
            Person.id,
            Person.name,
            Person.unique_name,
            func.count(MP.match_id).label("matches"),
            func.max(M.start_date).label("last_match"),
        )
        .join(MP, MP.person_id == Person.id)
        .join(M, M.id == MP.match_id)
        .where(
            or_(
                Person.name.ilike(pattern, escape="\\"),
                Person.unique_name.ilike(pattern, escape="\\"),
                Person.id.in_(alias_match),
            )
        )
        .group_by(Person.id, Person.name, Person.unique_name)
        .order_by(func.count(MP.match_id).desc(), Person.name)
        .limit(limit)
    ).all()
    ids = [r.id for r in rows]
    aliases = _aliases(db, ids)
    main_team = _main_teams(db, ids)
    return [
        PlayerSearchResult(
            id=r.id,
            name=r.name,
            unique_name=r.unique_name if r.unique_name != r.name else None,
            also_known_as=aliases.get(r.id, []),
            team=main_team.get(r.id),
            matches=r.matches,
            last_match=r.last_match,
        )
        for r in rows
    ]


def _aliases(db: Session, ids: list[int]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = defaultdict(list)
    if ids:
        for pid, alias in db.execute(
            select(PersonAlias.person_id, PersonAlias.alias)
            .where(PersonAlias.person_id.in_(ids))
            .order_by(func.length(PersonAlias.alias).desc(), PersonAlias.alias)
        ):
            out[pid].append(alias)
    return out


def _main_teams(db: Session, ids: list[int]) -> dict[int, str]:
    """Each player's most frequent team, to tell apart people with the same name."""
    if not ids:
        return {}
    counts = (
        select(MP.person_id, MP.team_id, func.count().label("n"))
        .where(MP.person_id.in_(ids))
        .group_by(MP.person_id, MP.team_id)
        .subquery()
    )
    best: dict[int, tuple[int, str]] = {}
    for pid, name, n in db.execute(
        select(counts.c.person_id, Team.name, counts.c.n).join(Team, Team.id == counts.c.team_id)
    ):
        if pid not in best or n > best[pid][0]:
            best[pid] = (n, name)
    return {pid: name for pid, (_, name) in best.items()}


def _get_player_or_404(db: Session, player_id: int) -> Person:
    person = db.get(Person, player_id)
    played = person is not None and db.scalar(
        select(MP.match_id).where(MP.person_id == player_id).limit(1)
    )
    if person is None or not played:
        raise NotFoundError(f"Cricket player {player_id} not found")
    return person


def _format_order(match_type: str) -> tuple[int, str]:
    order = ["Test", "ODI", "T20I", "T20", "IT20", "MDM", "ODM"]
    return (order.index(match_type) if match_type in order else len(order), match_type)


def player_profile(db: Session, player_id: int, f: stats.StatsFilters) -> PlayerProfile:
    person = _get_player_or_404(db, player_id)

    overview = db.execute(
        select(
            func.count(MP.match_id),
            func.min(M.start_date),
            func.max(M.start_date),
            func.min(M.gender),
            func.min(M.data_source_id),
        )
        .join(M, M.id == MP.match_id)
        .where(MP.person_id == player_id)
    ).one()
    team_rows = db.execute(
        select(MP.team_id, func.count())
        .where(MP.person_id == player_id)
        .group_by(MP.team_id)
        .order_by(func.count().desc())
    ).all()
    teams = _team_refs(db, {t for t, _ in team_rows})

    matches = stats.matches_by_format(db, player_id, f)
    batting = stats.group_by_format(stats.player_batting_innings(db, player_id, f))
    bowling = stats.group_by_format(stats.player_bowling_innings(db, player_id, f))
    fielding = stats.group_by_format(stats.player_fielding(db, player_id, f))

    batting_rows = []
    for mt in sorted(batting, key=_format_order):
        s = stats.summarize_batting(batting[mt])
        batting_rows.append(
            BattingCareer(
                match_type=mt,
                matches=matches.get(mt, 0),
                innings=s.innings,
                not_outs=s.not_outs,
                runs=s.runs,
                balls=s.balls,
                highest_score=s.highest_score,
                average=s.average,
                strike_rate=s.strike_rate,
                hundreds=s.hundreds,
                fifties=s.fifties,
                ducks=s.ducks,
                fours=s.fours,
                sixes=s.sixes,
            )
        )
    bowling_rows = []
    for mt in sorted(bowling, key=_format_order):
        b = stats.summarize_bowling(bowling[mt])
        bowling_rows.append(
            BowlingCareer(
                match_type=mt,
                matches=matches.get(mt, 0),
                innings=b.innings,
                balls=b.balls,
                overs=b.overs,
                maidens=b.maidens,
                runs=b.runs,
                wickets=b.wickets,
                best=b.best,
                average=b.average,
                economy=b.economy,
                strike_rate=b.strike_rate,
                four_wickets=b.four_wickets,
                five_wickets=b.five_wickets,
            )
        )

    # Every format played appears, even with no catches (a zero is a real figure).
    fielding_rows = [
        FieldingCareer(
            match_type=mt,
            matches=matches.get(mt, 0),
            catches=sum(r.catches for r in fielding.get(mt, [])),
            stumpings=sum(r.stumpings for r in fielding.get(mt, [])),
            run_outs=sum(r.run_outs for r in fielding.get(mt, [])),
        )
        for mt in sorted(set(batting) | set(bowling) | set(fielding), key=_format_order)
        if matches.get(mt)
    ]

    source = repo.get_source(db, overview[4])
    return PlayerProfile(
        id=person.id,
        name=person.name,
        unique_name=person.unique_name if person.unique_name != person.name else None,
        also_known_as=_aliases(db, [person.id]).get(person.id, []),
        gender=overview[3],
        matches=overview[0],
        first_match=overview[1],
        last_match=overview[2],
        teams=[TeamCount(team=teams[t], matches=n) for t, n in team_rows],
        batting=batting_rows,
        bowling=bowling_rows,
        fielding=fielding_rows,
        source=SourceRef(
            slug=source.slug, name=source.name, kind=source.kind, attribution=source.attribution
        ),
    )


def player_innings(db: Session, player_id: int, f: stats.StatsFilters, limit: int) -> PlayerInnings:
    _get_player_or_404(db, player_id)
    bat = stats.player_batting_innings(db, player_id, f)[-limit:][::-1]
    bowl = stats.player_bowling_innings(db, player_id, f)[-limit:][::-1]
    teams = _team_refs(db, {r.opponent_id for r in bat} | {r.opponent_id for r in bowl})
    return PlayerInnings(
        batting=[
            BattingInningsEntry(
                match_id=r.match_id,
                date=r.date,
                match_type=r.match_type,
                opponent=teams[r.opponent_id],
                runs=r.runs,
                balls=r.balls,
                fours=r.fours,
                sixes=r.sixes,
                not_out=not r.dismissed,
            )
            for r in bat
        ],
        bowling=[
            BowlingInningsEntry(
                match_id=r.match_id,
                date=r.date,
                match_type=r.match_type,
                opponent=teams[r.opponent_id],
                overs=_overs(r.balls, r.balls_per_over),
                maidens=r.maidens,
                runs=r.runs,
                wickets=r.wickets,
            )
            for r in bowl
        ],
    )


# --------------------------------------------------------------------------- leaderboards


def _names(db: Session, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.execute(select(Person.id, Person.name).where(Person.id.in_(ids)))
    return {pid: name for pid, name in rows}


def batting_leaders(
    db: Session, f: stats.StatsFilters, sort: str, min_innings: int, limit: int
) -> list[BattingLeader]:
    rows = db.execute(stats.batting_leaders_query(f, sort, min_innings, limit)).mappings().all()
    names = _names(db, [r["person_id"] for r in rows])
    out = []
    for rank, r in enumerate(rows, start=1):
        runs, balls, outs = int(r["runs"]), int(r["balls"]), int(r["dismissals"])
        out.append(
            BattingLeader(
                rank=rank,
                player=PlayerRef(id=r["person_id"], name=names[r["person_id"]]),
                innings=r["innings"],
                runs=runs,
                balls=balls,
                not_outs=r["innings"] - outs,
                highest=int(r["highest"]),
                average=round(runs / outs, 2) if outs else None,
                strike_rate=round(runs * 100 / balls, 2) if balls else None,
                hundreds=int(r["hundreds"]),
                fifties=int(r["fifties"]),
                fours=int(r["fours"]),
                sixes=int(r["sixes"]),
            )
        )
    return out


def bowling_leaders(
    db: Session, f: stats.StatsFilters, sort: str, min_innings: int, limit: int
) -> list[BowlingLeader]:
    rows = db.execute(stats.bowling_leaders_query(f, sort, min_innings, limit)).mappings().all()
    names = _names(db, [r["person_id"] for r in rows])
    out = []
    for rank, r in enumerate(rows, start=1):
        balls, runs, wkts = int(r["balls"]), int(r["runs"]), int(r["wickets"])
        overs_float = float(r["overs_float"])
        six_ball = r["min_bpo"] == 6 and r["max_bpo"] == 6
        out.append(
            BowlingLeader(
                rank=rank,
                player=PlayerRef(id=r["person_id"], name=names[r["person_id"]]),
                innings=r["innings"],
                balls=balls,
                overs=_overs(balls, 6) if six_ball else None,
                runs=runs,
                wickets=wkts,
                average=round(runs / wkts, 2) if wkts else None,
                economy=round(runs / overs_float, 2) if overs_float else None,
                strike_rate=round(balls / wkts, 2) if wkts else None,
                five_wickets=int(r["five_wickets"]),
            )
        )
    return out


# --------------------------------------------------------------------------- teams


def head_to_head(db: Session, team_id: int, opponent_id: int, match_type: str | None) -> HeadToHead:
    teams = _team_refs(db, {team_id, opponent_id})
    if team_id not in teams or opponent_id not in teams:
        raise NotFoundError("Team not found")
    stmt = select(
        func.count(),
        func.sum(case((M.winner_id == team_id, 1), else_=0)),
        func.sum(case((M.winner_id == opponent_id, 1), else_=0)),
        func.sum(case((M.result == "tie", 1), else_=0)),
        func.sum(case((M.result == "draw", 1), else_=0)),
        func.sum(case((M.result == "no result", 1), else_=0)),
    ).where(
        or_(
            and_(M.team1_id == team_id, M.team2_id == opponent_id),
            and_(M.team1_id == opponent_id, M.team2_id == team_id),
        )
    )
    if match_type:
        stmt = stmt.where(stats.format_condition(match_type))
    played, won, lost, tied, drawn, no_result = db.execute(stmt).one()
    return HeadToHead(
        team=teams[team_id],
        opponent=teams[opponent_id],
        played=played,
        won=won or 0,
        lost=lost or 0,
        tied=tied or 0,
        drawn=drawn or 0,
        no_result=no_result or 0,
    )


# --------------------------------------------------------------------------- progression


def match_progression(db: Session, match_id: int) -> MatchProgression:
    match = repo.get_match(db, match_id)
    if match is None:
        raise NotFoundError(f"Cricket match {match_id} not found")
    D, W, Inn = CricketDelivery, CricketWicket, CricketInnings
    team_wickets = (
        select(W.delivery_id, func.count().label("n"))
        .where(W.kind.not_in(NOT_A_TEAM_WICKET))
        .group_by(W.delivery_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Inn.id,
            D.over_number,
            func.sum(D.runs_total),
            func.coalesce(func.sum(team_wickets.c.n), 0),
        )
        .join(Inn, Inn.id == D.innings_id)
        .outerjoin(team_wickets, team_wickets.c.delivery_id == D.id)
        .where(Inn.match_id == match_id)
        .group_by(Inn.id, D.over_number)
        .order_by(Inn.id, D.over_number)
    ).all()
    per_innings: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    for innings_id, over, runs, wkts in rows:
        per_innings[innings_id].append((over, int(runs), int(wkts)))

    innings = repo.innings_for_match(db, match_id)
    teams = _team_refs(db, {i.batting_team_id for i in innings})
    result = []
    for inn in innings:
        # Penalty runs awarded before the innings count from the start of the worm.
        points, cum_r, cum_w = [], inn.penalty_runs_pre, 0
        for over, runs, wkts in per_innings.get(inn.id, []):
            cum_r += runs
            cum_w += wkts
            points.append(
                OverPoint(
                    over=over + 1,
                    runs=runs,
                    wickets=wkts,
                    cumulative_runs=cum_r,
                    cumulative_wickets=cum_w,
                )
            )
        if points and inn.penalty_runs_post:
            last = points[-1]
            points[-1] = last.model_copy(
                update={"cumulative_runs": last.cumulative_runs + inn.penalty_runs_post}
            )
        result.append(
            InningsProgression(
                number=inn.number,
                batting_team=teams[inn.batting_team_id],
                is_super_over=inn.is_super_over,
                overs=points,
            )
        )
    return MatchProgression(match_id=match_id, innings=result)


# --------------------------------------------------------------------------- team & venue pages


def _source_for(db: Session, match_filter: ColumnElement[bool]) -> SourceRef:
    source_id = db.scalar(select(M.data_source_id).where(match_filter).limit(1))
    s = repo.get_source(db, source_id) if source_id is not None else None
    if s is None:
        raise NotFoundError("No imported matches")
    return SourceRef(slug=s.slug, name=s.name, kind=s.kind, attribution=s.attribution)


def team_profile(db: Session, team_id: int, match_type: str | None) -> TeamProfile:
    team = db.get(Team, team_id)
    if team is None or team.sport != "cricket":
        raise NotFoundError(f"Cricket team {team_id} not found")
    involved = or_(M.team1_id == team_id, M.team2_id == team_id)
    conds = [involved] + ([stats.format_condition(match_type)] if match_type else [])
    fmt = stats.format_expr()
    won = case((M.winner_id == team_id, 1), else_=0)
    lost = case((and_(M.winner_id.is_not(None), M.winner_id != team_id), 1), else_=0)

    records = []
    for r in db.execute(
        select(
            fmt,
            func.count(),
            func.sum(won),
            func.sum(lost),
            func.sum(case((M.result == "tie", 1), else_=0)),
            func.sum(case((M.result == "draw", 1), else_=0)),
            func.sum(case((M.result == "no result", 1), else_=0)),
            func.min(M.start_date),
            func.max(M.start_date),
        )
        .where(*conds)
        .group_by(fmt)
    ):
        mt, played, w, lo, tied, drawn, nr, first, last = r
        decided = played - nr
        records.append(
            TeamRecord(
                match_type=mt,
                played=played,
                won=w,
                lost=lo,
                tied=tied,
                drawn=drawn,
                no_result=nr,
                win_pct=round(w * 100 / decided, 1) if decided else None,
                first_match=first,
                last_match=last,
            )
        )
    if not records and match_type is None:
        raise NotFoundError(f"Cricket team {team_id} has no imported matches")
    records.sort(key=lambda r: _format_order(r.match_type))

    opponent = case((M.team1_id == team_id, M.team2_id), else_=M.team1_id)
    opp_rows = db.execute(
        select(opponent, func.count(), func.sum(won), func.sum(lost))
        .where(*conds)
        .group_by(opponent)
        .order_by(func.count().desc(), opponent)
        .limit(10)
    ).all()
    teams = _team_refs(db, {o for o, *_ in opp_rows})

    f = stats.StatsFilters(match_type=match_type, team_id=team_id)
    return TeamProfile(
        team=TeamRead(id=team.id, name=team.name, gender=team.gender),
        records=records,
        opponents=[
            OpponentRecord(opponent=teams[o], played=n, won=w, lost=lo) for o, n, w, lo in opp_rows
        ],
        top_batters=batting_leaders(db, f, "runs", 1, 5),
        top_bowlers=bowling_leaders(db, f, "wickets", 1, 5),
        source=_source_for(db, involved),
    )


def list_venues(db: Session, q: str | None, limit: int) -> list[VenueListItem]:
    """Venues with at least one imported match, busiest first."""
    stmt = (
        select(Venue.id, Venue.name, Venue.city, func.count(M.id))
        .join(M, M.venue_id == Venue.id)
        .group_by(Venue.id, Venue.name, Venue.city)
        .order_by(func.count(M.id).desc(), Venue.name)
        .limit(limit)
    )
    if q:
        pattern = f"%{_escape_like(q)}%"
        stmt = stmt.where(
            or_(Venue.name.ilike(pattern, escape="\\"), Venue.city.ilike(pattern, escape="\\"))
        )
    return [VenueListItem(id=i, name=n, city=c, matches=k) for i, n, c, k in db.execute(stmt)]


def _innings_totals(db: Session, venue_id: int, match_type: str | None) -> list[dict[str, Any]]:
    """Total and team wickets of every (non super over) innings played at the venue."""
    Inn, D, W = CricketInnings, CricketDelivery, CricketWicket
    conds = [M.venue_id == venue_id, Inn.is_super_over.is_(False)]
    if match_type:
        conds.append(stats.format_condition(match_type))
    runs = (
        select(D.innings_id, func.sum(D.runs_total).label("runs"))
        .join(Inn, Inn.id == D.innings_id)
        .join(M, M.id == Inn.match_id)
        .where(*conds)
        .group_by(D.innings_id)
        .subquery()
    )
    wkts = (
        select(D.innings_id, func.count().label("wickets"))
        .join(W, W.delivery_id == D.id)
        .join(Inn, Inn.id == D.innings_id)
        .join(M, M.id == Inn.match_id)
        .where(*conds, W.kind.not_in(NOT_A_TEAM_WICKET))
        .group_by(D.innings_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Inn.match_id,
            Inn.number,
            Inn.batting_team_id,
            M.team1_id,
            M.team2_id,
            stats.format_expr().label("match_type"),
            M.start_date,
            M.winner_id,
            (func.coalesce(runs.c.runs, 0) + Inn.penalty_runs_pre + Inn.penalty_runs_post).label(
                "total"
            ),
            func.coalesce(wkts.c.wickets, 0).label("wickets"),
        )
        .join(M, M.id == Inn.match_id)
        .outerjoin(runs, runs.c.innings_id == Inn.id)
        .outerjoin(wkts, wkts.c.innings_id == Inn.id)
        .where(*conds, Inn.forfeited.is_(False))
        .order_by(Inn.match_id, Inn.number)
    ).mappings()
    return [dict(r) for r in rows]


def venue_profile(db: Session, venue_id: int, match_type: str | None) -> VenueProfile:
    venue = db.get(Venue, venue_id)
    # Venues are shared with football: a ground counts only if cricket was played there.
    if venue is None or db.scalar(select(M.id).where(M.venue_id == venue_id).limit(1)) is None:
        raise NotFoundError(f"Cricket venue {venue_id} not found")
    innings = _innings_totals(db, venue_id, match_type)

    by_format: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in innings:
        by_format[r["match_type"]].append(r)
        if r["match_type"] == "T20I":  # "T20" = all T20 matches here, as everywhere
            by_format["T20"].append(r)
    teams = _team_refs(db, {t for r in innings for t in (r["team1_id"], r["team2_id"])})

    def total_ref(r: dict[str, Any]) -> InningsTotal:
        other = r["team2_id"] if r["batting_team_id"] == r["team1_id"] else r["team1_id"]
        return InningsTotal(
            match_id=r["match_id"],
            date=r["start_date"],
            team=teams[r["batting_team_id"]],
            opponent=teams[other],
            total=r["total"],
            wickets=r["wickets"],
        )

    records = []
    for mt, rows in by_format.items():
        first = {r["match_id"]: r for r in rows if r["number"] == 1}
        decided = [r for r in first.values() if r["winner_id"] is not None]
        bat_first_won = sum(r["winner_id"] == r["batting_team_id"] for r in decided)
        all_out = [r for r in rows if r["wickets"] >= 10]
        highest = max(rows, key=lambda r: (r["total"], -r["match_id"]))
        lowest = min(all_out, key=lambda r: (r["total"], r["match_id"])) if all_out else None
        records.append(
            VenueRecord(
                match_type=mt,
                matches=len({r["match_id"] for r in rows}),
                results=len(decided),
                won_batting_first=bat_first_won,
                won_batting_second=len(decided) - bat_first_won,
                avg_first_innings=(
                    round(sum(r["total"] for r in decided) / len(decided), 1) if decided else None
                ),
                highest_total=total_ref(highest),
                lowest_all_out=total_ref(lowest) if lowest else None,
            )
        )
    records.sort(key=lambda r: _format_order(r.match_type))

    f = stats.StatsFilters(match_type=match_type, venue_id=venue_id)
    return VenueProfile(
        venue=VenueRef(id=venue.id, name=venue.name, city=venue.city),
        records=records,
        top_batters=batting_leaders(db, f, "runs", 1, 5),
        top_bowlers=bowling_leaders(db, f, "wickets", 1, 5),
        source=_source_for(db, M.venue_id == venue_id),
    )
