"""Football players, leaderboards, teams and tournaments, read from fb_player_match.

Definitions are in app/football/player_stats.py and docs/football-statistics.md. Extra
rules here:
- Appearances = matches with minutes played; unused substitutes are not appearances.
- Per-90 rates need at least 90 minutes; leaderboards of rates default to 270 minutes.
- Team records: a match decided on penalties is a draw (as in official records); shoot-outs
  are counted separately.
- Group tables: 3 points for a win, 1 for a draw; ranked by points, goal difference, goals
  scored. Further tie-breakers (head-to-head, fair play, drawing of lots) are NOT applied,
  so teams level on all three may be listed in a different order from the official table.
  StatsBomb does not name the groups, so they are numbered by their first match.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.football.coverage import season_coverage
from app.football.models import (
    FootballCompetition,
    FootballEvent,
    FootballMatch,
    FootballPlayerMatch,
    FootballSeason,
    FootballShot,
)
from app.football.schemas import (
    CompetitionRef,
    FootballLeader,
    FootballPlayerProfile,
    FootballPlayerSearchResult,
    FootballTeamProfile,
    GroupTable,
    KnockoutRound,
    Per90,
    PlayerMatchEntry,
    PlayerSeasonRow,
    PlayerTotals,
    SeasonOverview,
    SeasonRef,
    Standing,
    TeamSeasonRecord,
)
from app.football.service import _source, _summaries, list_competitions
from app.shared.models import Person, PersonAlias, Team
from app.shared.schemas import PlayerRef, TeamRef

PM, M, S = FootballPlayerMatch, FootballMatch, FootballSeason
SHOOTOUT = 5

SUM_FIELDS = (
    "goals",
    "penalty_goals",
    "own_goals",
    "assists",
    "shots",
    "shots_on_target",
    "xg",
    "npxg",
    "key_passes",
    "passes",
    "passes_completed",
    "crosses",
    "dribbles",
    "dribbles_completed",
    "tackles",
    "tackles_won",
    "interceptions",
    "yellow_cards",
    "red_cards",
    "through_balls",
    "carries",
    "pressures",
    "ball_recoveries",
    "clearances",
    "blocks",
    "aerials_won",
    "fouls_committed",
    "fouls_won",
    "dispossessed",
    "saves",
    "goals_conceded",
)

TOTAL_SORTS = (
    "goals",
    "assists",
    "goals_assists",
    "xg",
    "npxg",
    "shots",
    "key_passes",
    "dribbles_completed",
    "tackles_won",
    "interceptions",
    "passes_completed",
    "through_balls",
    "carries",
    "pressures",
    "ball_recoveries",
    "clearances",
    "blocks",
    "aerials_won",
    "fouls_won",
    "saves",
)
RATE_SORTS = (
    "goals_per90",
    "assists_per90",
    "xg_per90",
    "npxg_per90",
    "key_passes_per90",
    "pressures_per90",
    "ball_recoveries_per90",
)
SORTS = TOTAL_SORTS + RATE_SORTS
RATE_MIN_MINUTES = 270


@dataclass(frozen=True)
class PlayerFilters:
    competition_id: int | None = None
    season_id: int | None = None
    team_id: int | None = None
    gender: str | None = None


def _conditions(f: PlayerFilters) -> list[ColumnElement[bool]]:
    conds: list[ColumnElement[bool]] = [PM.minutes.is_not(None)]
    if f.season_id is not None:
        conds.append(M.season_id == f.season_id)
    if f.competition_id is not None:
        conds.append(S.competition_id == f.competition_id)
    if f.team_id is not None:
        conds.append(PM.team_id == f.team_id)
    if f.gender:
        conds.append(FootballCompetition.gender == f.gender)
    return conds


def _aggregates() -> list[Any]:
    return [
        func.count().label("appearances"),
        func.sum(case((PM.started, 1), else_=0)).label("starts"),
        func.sum(PM.minutes).label("minutes"),
        *[func.sum(getattr(PM, name)).label(name) for name in SUM_FIELDS],
    ]


def _base(f: PlayerFilters, *cols: Any) -> Any:
    return (
        select(*cols)
        .select_from(PM)
        .join(M, M.id == PM.match_id)
        .join(S, S.id == M.season_id)
        .join(FootballCompetition, FootballCompetition.id == S.competition_id)
        .where(*_conditions(f))
    )


def _per90(r: Any) -> Per90 | None:
    minutes = int(r.minutes or 0)
    if minutes < 90:
        return None
    k = 90 / minutes
    return Per90(
        goals=round(r.goals * k, 2),
        assists=round(r.assists * k, 2),
        xg=round(float(r.xg) * k, 2),
        npxg=round(float(r.npxg) * k, 2),
        shots=round(r.shots * k, 2),
        key_passes=round(r.key_passes * k, 2),
        tackles_won=round(r.tackles_won * k, 2),
        interceptions=round(r.interceptions * k, 2),
        pressures=round(r.pressures * k, 2),
        ball_recoveries=round(r.ball_recoveries * k, 2),
        clearances=round(r.clearances * k, 2),
        aerials_won=round(r.aerials_won * k, 2),
    )


def _totals(r: Any) -> dict[str, Any]:
    values: dict[str, Any] = {name: int(getattr(r, name) or 0) for name in SUM_FIELDS}
    values["xg"] = round(float(r.xg or 0), 2)
    values["npxg"] = round(float(r.npxg or 0), 2)
    return {
        "appearances": int(r.appearances or 0),
        "starts": int(r.starts or 0),
        "minutes": int(r.minutes or 0),
        **values,
        "pass_accuracy": round(r.passes_completed * 100 / r.passes, 1) if r.passes else None,
        "per90": _per90(r),
    }


def _empty_totals() -> PlayerTotals:
    zero = {name: 0 for name in SUM_FIELDS}
    return PlayerTotals(appearances=0, starts=0, minutes=0, pass_accuracy=None, per90=None, **zero)


# --------------------------------------------------------------------------- search


def _escape_like(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_players(db: Session, q: str, limit: int) -> list[FootballPlayerSearchResult]:
    """Players whose known name or full name contains `q`, most appearances first."""
    pattern = f"%{_escape_like(q)}%"
    aliased_ids = select(PersonAlias.person_id).where(PersonAlias.alias.ilike(pattern, escape="\\"))
    rows = db.execute(
        select(
            Person.id,
            Person.name,
            Person.full_name,
            Person.country,
            func.count(PM.match_id).label("apps"),
        )
        .join(PM, PM.person_id == Person.id)
        .where(
            PM.minutes.is_not(None),
            or_(Person.name.ilike(pattern, escape="\\"), Person.id.in_(aliased_ids)),
        )
        .group_by(Person.id, Person.name, Person.full_name, Person.country)
        .order_by(func.count(PM.match_id).desc(), Person.name)
        .limit(limit)
    ).all()
    teams = _main_team(db, [r.id for r in rows], PlayerFilters())
    return [
        FootballPlayerSearchResult(
            id=r.id,
            name=r.name,
            full_name=r.full_name,
            country=r.country,
            team=teams[r.id].name if r.id in teams else None,
            appearances=r.apps,
        )
        for r in rows
    ]


def _main_team(db: Session, ids: list[int], f: PlayerFilters) -> dict[int, TeamRef]:
    """Each player's team with the most minutes in the selection."""
    if not ids:
        return {}
    best: dict[int, tuple[int, TeamRef]] = {}
    for pid, team_id, team_name, minutes in db.execute(
        _base(f, PM.person_id, PM.team_id, Team.name, func.sum(PM.minutes))
        .join(Team, Team.id == PM.team_id)
        .where(PM.person_id.in_(ids))
        .group_by(PM.person_id, PM.team_id, Team.name)
    ):
        if pid not in best or minutes > best[pid][0]:
            best[pid] = (minutes, TeamRef(id=team_id, name=team_name))
    return {pid: ref for pid, (_, ref) in best.items()}


# --------------------------------------------------------------------------- players


def _competition_ref(m: FootballMatch) -> CompetitionRef:
    return CompetitionRef(id=m.season.competition.id, name=m.season.competition.name)


def _score_for(m: FootballMatch, team_id: int) -> str:
    home = m.home_team_id == team_id
    gf, ga = (m.home_score, m.away_score) if home else (m.away_score, m.home_score)
    text = f"{gf}-{ga}"
    if m.home_penalties is not None and m.away_penalties is not None:
        pf, pa = (
            (m.home_penalties, m.away_penalties) if home else (m.away_penalties, m.home_penalties)
        )
        text += f" ({'won' if pf > pa else 'lost'} {pf}-{pa} on pens)"
    return text


def player_profile(db: Session, player_id: int, f: PlayerFilters) -> FootballPlayerProfile:
    person = db.get(Person, player_id)
    if person is None:
        raise NotFoundError(f"Football player {player_id} not found")
    any_match = db.scalar(select(PM.match_id).where(PM.person_id == player_id).limit(1))
    if any_match is None:
        raise NotFoundError(f"Football player {player_id} not found")

    total = db.execute(_base(f, *_aggregates()).where(PM.person_id == player_id)).one()
    totals = PlayerTotals(**_totals(total)) if total.appearances else _empty_totals()

    seasons = []
    for r in db.execute(
        _base(
            f,
            FootballCompetition.id.label("cid"),
            FootballCompetition.name.label("cname"),
            S.id.label("sid"),
            S.name.label("sname"),
            PM.team_id,
            Team.name.label("tname"),
            func.min(M.match_date).label("first"),
            *_aggregates(),
        )
        .join(Team, Team.id == PM.team_id)
        .where(PM.person_id == player_id)
        .group_by(
            FootballCompetition.id, FootballCompetition.name, S.id, S.name, PM.team_id, Team.name
        )
        .order_by(func.min(M.match_date).desc())
    ):
        seasons.append(
            PlayerSeasonRow(
                competition=CompetitionRef(id=r.cid, name=r.cname),
                season=SeasonRef(id=r.sid, name=r.sname),
                team=TeamRef(id=r.team_id, name=r.tname),
                **_totals(r),
            )
        )

    match_rows = db.execute(
        select(PM, M)
        .join(M, M.id == PM.match_id)
        .join(S, S.id == M.season_id)
        .join(FootballCompetition, FootballCompetition.id == S.competition_id)
        .where(PM.person_id == player_id, *_conditions(f)[1:])
        .order_by(M.match_date.desc(), M.id.desc())
        .limit(50)
    ).all()
    team_ids = {t for pm, m in match_rows for t in (m.home_team_id, m.away_team_id)}
    teams = (
        {t.id: t for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))} if team_ids else {}
    )
    matches = []
    for pm, m in match_rows:
        opponent = m.away_team_id if pm.team_id == m.home_team_id else m.home_team_id
        matches.append(
            PlayerMatchEntry(
                match_id=m.id,
                match_date=m.match_date,
                competition=CompetitionRef(
                    id=m.season.competition.id, name=m.season.competition.name
                ),
                season=SeasonRef(id=m.season.id, name=m.season.name),
                stage=m.stage,
                team=TeamRef(id=pm.team_id, name=teams[pm.team_id].name),
                opponent=TeamRef(id=opponent, name=teams[opponent].name),
                score=_score_for(m, pm.team_id),
                started=pm.started,
                minutes=pm.minutes,
                goals=pm.goals,
                assists=pm.assists,
                shots=pm.shots,
                xg=round(pm.xg, 2),
            )
        )

    team_refs = []
    seen: set[int] = set()
    for s in seasons:
        if s.team.id not in seen:
            seen.add(s.team.id)
            team_refs.append(s.team)

    return FootballPlayerProfile(
        id=person.id,
        name=person.name,
        full_name=person.full_name,
        country=person.country,
        teams=team_refs,
        totals=totals,
        seasons=seasons,
        matches=matches,
        source=_source(db, person.data_source_id),
    )


# --------------------------------------------------------------------------- leaderboards


def _sort_value(sort: str) -> Any:
    minutes = func.sum(PM.minutes)
    per90 = {
        "goals_per90": PM.goals,
        "assists_per90": PM.assists,
        "xg_per90": PM.xg,
        "npxg_per90": PM.npxg,
        "key_passes_per90": PM.key_passes,
        "pressures_per90": PM.pressures,
        "ball_recoveries_per90": PM.ball_recoveries,
    }
    if sort in per90:
        return func.sum(per90[sort]) * 90.0 / func.nullif(minutes, 0)
    if sort == "goals_assists":
        return func.sum(PM.goals + PM.assists)
    return func.sum(getattr(PM, sort))


def leaders(
    db: Session, f: PlayerFilters, sort: str, min_minutes: int | None, limit: int
) -> list[FootballLeader]:
    if sort not in SORTS:
        raise AppError(f"sort must be one of: {', '.join(SORTS)}")
    if min_minutes is None:
        min_minutes = RATE_MIN_MINUTES if sort in RATE_SORTS else 0
    value = _sort_value(sort).label("value")
    rows = db.execute(
        _base(f, PM.person_id, Person.name, value, *_aggregates())
        .join(Person, Person.id == PM.person_id)
        .group_by(PM.person_id, Person.name)
        .having(func.sum(PM.minutes) >= max(min_minutes, 1), _sort_value(sort) > 0)
        .order_by(value.desc(), func.sum(PM.minutes).asc(), Person.name)
        .limit(limit)
    ).all()
    teams = _main_team(db, [r.person_id for r in rows], f)
    out = []
    rank = 0
    previous: float | None = None
    for i, r in enumerate(rows, start=1):
        v = round(float(r.value), 2)
        if v != previous:  # equal values share a rank ("1, 2, 2, 4")
            rank, previous = i, v
        out.append(
            FootballLeader(
                rank=rank,
                player=PlayerRef(id=r.person_id, name=r.name),
                team=teams[r.person_id],
                value=v,
                **_totals(r),
            )
        )
    return out


# --------------------------------------------------------------------------- teams


def _xg_by_match_team(db: Session, match_ids: list[int]) -> dict[tuple[int, int], float]:
    if not match_ids:
        return {}
    rows = db.execute(
        select(FootballEvent.match_id, FootballEvent.team_id, func.sum(FootballShot.xg))
        .join(
            FootballShot,
            and_(
                FootballShot.match_id == FootballEvent.match_id,
                FootballShot.idx == FootballEvent.idx,
            ),
        )
        .where(FootballEvent.match_id.in_(match_ids), FootballEvent.period != SHOOTOUT)
        .group_by(FootballEvent.match_id, FootballEvent.team_id)
    )
    return {(m, t): float(xg or 0) for m, t, xg in rows}


def team_profile(db: Session, team_id: int, season_id: int | None) -> FootballTeamProfile:
    team = db.get(Team, team_id)
    if team is None or team.sport != "football":
        raise NotFoundError(f"Football team {team_id} not found")
    stmt = select(M).where(or_(M.home_team_id == team_id, M.away_team_id == team_id))
    if season_id is not None:
        stmt = stmt.where(M.season_id == season_id)
    matches = list(db.scalars(stmt.order_by(M.match_date.desc(), M.id.desc())))
    if not matches and season_id is None:
        raise NotFoundError(f"Football team {team_id} has no imported matches")
    xg = _xg_by_match_team(db, [m.id for m in matches])

    records: dict[int, dict[str, Any]] = {}
    for m in matches:
        home = m.home_team_id == team_id
        opp = m.away_team_id if home else m.home_team_id
        gf, ga = (m.home_score, m.away_score) if home else (m.away_score, m.home_score)
        rec = records.setdefault(
            m.season_id,
            {
                "competition": _competition_ref(m),
                "season": SeasonRef(id=m.season.id, name=m.season.name),
                "played": 0, "won": 0, "drawn": 0, "lost": 0,
                "goals_for": 0, "goals_against": 0, "xg_for": 0.0, "xg_against": 0.0,
                "shootouts_won": 0, "shootouts_lost": 0,
            },
        )  # fmt: skip
        rec["played"] += 1
        rec["won"] += gf > ga
        rec["drawn"] += gf == ga
        rec["lost"] += gf < ga
        rec["goals_for"] += gf
        rec["goals_against"] += ga
        rec["xg_for"] += xg.get((m.id, team_id), 0.0)
        rec["xg_against"] += xg.get((m.id, opp), 0.0)
        if m.home_penalties is not None and m.away_penalties is not None:
            pf, pa = (
                (m.home_penalties, m.away_penalties)
                if home
                else (m.away_penalties, m.home_penalties)
            )
            rec["shootouts_won"] += pf > pa
            rec["shootouts_lost"] += pf < pa
    record_list = [
        TeamSeasonRecord(
            **{**r, "xg_for": round(r["xg_for"], 2), "xg_against": round(r["xg_against"], 2)}
        )
        for r in records.values()
    ]
    f = PlayerFilters(team_id=team_id, season_id=season_id)
    return FootballTeamProfile(
        team=TeamRef(id=team.id, name=team.name),
        gender=team.gender,
        records=record_list,
        matches=_summaries(db, matches),
        top_scorers=leaders(db, f, "goals", 0, 5),
        top_creators=leaders(db, f, "key_passes", 0, 5),
        source=_source(db, matches[0].data_source_id)
        if matches
        else _source(db, _any_source_id(db)),
    )


def _any_source_id(db: Session) -> int:
    source_id = db.scalar(select(M.data_source_id).limit(1))
    if source_id is None:
        raise NotFoundError("No football data imported")
    return int(source_id)


# --------------------------------------------------------------------------- seasons


def _groups(matches: list[FootballMatch]) -> list[list[FootballMatch]]:
    """Split group-stage matches into groups: teams that played each other."""
    parent: dict[int, int] = {}

    def find(t: int) -> int:
        parent.setdefault(t, t)
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    for m in matches:
        parent[find(m.home_team_id)] = find(m.away_team_id)
    by_root: dict[int, list[FootballMatch]] = defaultdict(list)
    for m in matches:
        by_root[find(m.home_team_id)].append(m)
    groups = list(by_root.values())
    groups.sort(key=lambda g: min((m.match_date, m.kick_off or "", m.id) for m in g))
    return groups


def is_table_stage(stage: str, matches: list[FootballMatch]) -> bool:
    """Groups and leagues get tables; knockout rounds get a list of results. A stage with
    another name is a league if every team in it plays at least three times (knockout
    rounds have one or two legs)."""
    name = stage.lower()
    if "group" in name or name == "regular season":
        return True
    played: Counter[int] = Counter()
    for m in matches:
        played[m.home_team_id] += 1
        played[m.away_team_id] += 1
    return len(played) >= 3 and min(played.values()) >= 3


def _group_label(raw: str | None) -> str | None:
    """StatsBomb writes "A" or "Group A" (and often nothing): normalise to "Group A"."""
    if not raw or not raw.strip():
        return None
    label = raw.strip()
    return label if label.lower().startswith("group") else f"Group {label}"


def _named_groups(
    groups: list[list[FootballMatch]],
) -> list[tuple[str, list[FootballMatch]]]:
    """Name groups by the label their matches carry when every group has its own;
    otherwise number them in order of their first match."""
    labels = []
    for g in groups:
        found = Counter(lbl for m in g if (lbl := _group_label(m.group_name)))
        labels.append(found.most_common(1)[0][0] if found else None)
    if all(labels) and len(set(labels)) == len(labels):
        return sorted(((str(lbl), g) for lbl, g in zip(labels, groups, strict=True)))
    return [(f"Group {i}", g) for i, g in enumerate(groups, start=1)]


def standings(matches: list[FootballMatch], names: dict[int, str]) -> list[Standing]:
    table: dict[int, dict[str, int]] = defaultdict(
        lambda: {"played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0}
    )
    for m in matches:
        for team, gf, ga in (
            (m.home_team_id, m.home_score, m.away_score),
            (m.away_team_id, m.away_score, m.home_score),
        ):
            row = table[team]
            row["played"] += 1
            row["won"] += gf > ga
            row["drawn"] += gf == ga
            row["lost"] += gf < ga
            row["gf"] += gf
            row["ga"] += ga

    def points(r: dict[str, int]) -> int:
        return 3 * r["won"] + r["drawn"]

    ordered = sorted(
        table.items(),
        key=lambda kv: (-points(kv[1]), -(kv[1]["gf"] - kv[1]["ga"]), -kv[1]["gf"], names[kv[0]]),
    )
    return [
        Standing(
            position=i,
            team=TeamRef(id=t, name=names[t]),
            played=r["played"],
            won=r["won"],
            drawn=r["drawn"],
            lost=r["lost"],
            goals_for=r["gf"],
            goals_against=r["ga"],
            goal_difference=r["gf"] - r["ga"],
            points=points(r),
        )
        for i, (t, r) in enumerate(ordered, start=1)
    ]


def season_overview(db: Session, season_id: int) -> SeasonOverview:
    season = db.get(S, season_id)
    if season is None:
        raise NotFoundError(f"Football season {season_id} not found")
    matches = list(
        db.scalars(select(M).where(M.season_id == season_id).order_by(M.match_date, M.id))
    )
    if not matches:
        raise NotFoundError(f"Football season {season_id} has no imported matches")
    team_ids = {t for m in matches for t in (m.home_team_id, m.away_team_id)}
    names = {t.id: t.name for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))}

    by_stage: dict[str, list[FootballMatch]] = defaultdict(list)
    for m in matches:
        by_stage[(m.stage or "Other matches").strip()].append(m)
    stages = sorted(by_stage.items(), key=lambda kv: min(m.match_date for m in kv[1]))
    groups: list[GroupTable] = []
    knockout: list[KnockoutRound] = []
    for stage, ms in stages:
        if not is_table_stage(stage, ms):
            knockout.append(KnockoutRound(stage=stage, matches=_summaries(db, ms)))
        elif "group" in stage.lower():
            groups += [
                GroupTable(name=name, stage=stage, standings=standings(g, names))
                for name, g in _named_groups(_groups(ms))
            ]
        else:  # a league stage: one table
            groups.append(GroupTable(name=stage, stage=stage, standings=standings(ms, names)))
    coverage = season_coverage([(m.home_team_id, m.away_team_id, m.stage) for m in matches], names)
    goals = sum(m.home_score + m.away_score for m in matches)
    competition = next(c for c in list_competitions(db) if c.id == season.competition_id)
    f = PlayerFilters(season_id=season_id)
    return SeasonOverview(
        competition=competition,
        season=SeasonRef(id=season.id, name=season.name),
        matches=len(matches),
        goals=goals,
        goals_per_match=round(goals / len(matches), 2),
        complete=coverage.complete,
        coverage_note=coverage.note,
        groups=groups,
        knockout=knockout,
        top_scorers=leaders(db, f, "goals", 0, 10),
        top_assists=leaders(db, f, "assists", 0, 10),
        top_xg=leaders(db, f, "xg", 0, 10),
        source=_source(db, matches[0].data_source_id),
    )
