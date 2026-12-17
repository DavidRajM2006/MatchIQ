"""Career statistics, derived from ball-by-ball data.

Three layers:
1. WRITE SIDE: `refresh_match_stats` turns one match's deliveries into ONE ROW PER PLAYER
   PER INNINGS (cr_batting_innings / cr_bowling_innings). It runs when a match is imported.
2. READ SIDE: player profiles, form charts and leaderboards all read those same rows, so
   the numbers can never disagree between pages — and requests stay fast.
3. Pure functions aggregate rows into career figures (easy to unit-test).

Definitions (standard cricket conventions; super-over innings are excluded):
- A batter "batted" in an innings if they faced a ball, were at the non-striker's end, or
  were dismissed. Dismissed = any wicket except "retired hurt" / "retired not out".
- Batting average = runs / dismissals (undefined with no dismissals).
- Batting strike rate = runs per 100 balls faced (wides are not balls faced).
- Bowling: balls = legal deliveries; runs conceded = off the bat + wides + no-balls;
  wickets = bowled, caught, c&b, lbw, stumped, hit wicket.
- Economy = runs per over, using each match's own balls-per-over.
- Bowling average = runs / wickets; bowling strike rate = balls / wicket.
- Best bowling = most wickets, then fewest runs. 5w = five or more wickets in an innings.
- Formats: Test, ODI, T20I (T20 internationals) and T20 = ALL T20 matches, internationals
  and leagues together (as on most cricket sites). So T20I figures are also inside T20.
- Fielding: catches (caught; a caught-and-bowled is the bowler's catch), stumpings, and
  run-outs credited to every fielder named. Substitute fielders are not credited.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Select, and_, case, delete, distinct, func, insert, select, union
from sqlalchemy.orm import Session

from app.cricket.models import (
    BOWLER_WICKET_KINDS,
    NOT_A_TEAM_WICKET,
    CricketBattingInnings,
    CricketBowlingInnings,
    CricketDelivery,
    CricketInnings,
    CricketMatch,
    CricketMatchPlayer,
    CricketWicket,
    CricketWicketFielder,
)

D, W, Inn, M = CricketDelivery, CricketWicket, CricketInnings, CricketMatch
WF = CricketWicketFielder


@dataclass(frozen=True)
class StatsFilters:
    match_type: str | None = None
    gender: str | None = None
    season: str | None = None
    team_id: int | None = None  # the player's team (batting team for batting, etc.)
    venue_id: int | None = None


FORMATS = ("Test", "ODI", "T20I", "T20")


def format_expr() -> Any:
    """A match's format: T20 internationals become "T20I"; everything else keeps its type."""
    return case(
        (and_(M.match_type == "T20", M.team_type == "international"), "T20I"),
        else_=M.match_type,
    )


def format_condition(fmt: str) -> Any:
    """Filter for a format. "T20" means every T20 match, internationals included."""
    if fmt == "T20I":
        return and_(M.match_type == "T20", M.team_type == "international")
    return M.match_type == fmt


def _match_conditions(f: StatsFilters) -> list[Any]:
    conds: list[Any] = [Inn.is_super_over.is_(False)]
    if f.match_type:
        conds.append(format_condition(f.match_type))
    if f.gender:
        conds.append(M.gender == f.gender)
    if f.season:
        conds.append(M.season == f.season)
    if f.venue_id is not None:
        conds.append(M.venue_id == f.venue_id)
    return conds


def _opponent_id() -> Any:
    """For a row joined to cr_innings + cr_match: the team that was NOT batting."""
    return case((M.team1_id == Inn.batting_team_id, M.team2_id), else_=M.team1_id)


# --------------------------------------------------------------------------- batting


def batting_from_deliveries(match_id: int) -> Select[*tuple[Any, ...]]:
    """WRITE SIDE: batting rows of one match, computed from its deliveries."""
    in_match = select(Inn.id).where(Inn.match_id == match_id)
    participants = union(
        select(D.innings_id, D.batter_id.label("pid")).where(D.innings_id.in_(in_match)),
        select(D.innings_id, D.non_striker_id.label("pid")).where(D.innings_id.in_(in_match)),
        select(D.innings_id, W.player_out_id.label("pid"))
        .join(D, D.id == W.delivery_id)
        .where(D.innings_id.in_(in_match)),
    ).subquery("participants")
    bat = (
        select(
            D.innings_id,
            D.batter_id.label("pid"),
            func.sum(D.runs_batter).label("runs"),
            func.sum(case((D.extras_wides == 0, 1), else_=0)).label("balls"),
            func.sum(case((and_(D.runs_batter == 4, D.non_boundary.is_(False)), 1), else_=0)).label(
                "fours"
            ),
            func.sum(case((and_(D.runs_batter == 6, D.non_boundary.is_(False)), 1), else_=0)).label(
                "sixes"
            ),
        )
        .where(D.innings_id.in_(in_match))
        .group_by(D.innings_id, D.batter_id)
        .subquery("bat")
    )
    outs = (
        select(
            D.innings_id,
            W.player_out_id.label("pid"),
            func.max(case((W.kind.not_in(NOT_A_TEAM_WICKET), 1), else_=0)).label("dismissed"),
        )
        .join(D, D.id == W.delivery_id)
        .where(D.innings_id.in_(in_match))
        .group_by(D.innings_id, W.player_out_id)
        .subquery("outs")
    )
    p = participants.c
    return (
        select(
            p.innings_id,
            p.pid.label("person_id"),
            func.coalesce(bat.c.runs, 0).label("runs"),
            func.coalesce(bat.c.balls, 0).label("balls"),
            func.coalesce(bat.c.fours, 0).label("fours"),
            func.coalesce(bat.c.sixes, 0).label("sixes"),
            func.coalesce(outs.c.dismissed, 0).label("dismissed"),
        )
        .select_from(participants)
        .outerjoin(bat, and_(bat.c.innings_id == p.innings_id, bat.c.pid == p.pid))
        .outerjoin(outs, and_(outs.c.innings_id == p.innings_id, outs.c.pid == p.pid))
    )


def batting_innings_query(
    f: StatsFilters, player_id: int | None = None
) -> Select[*tuple[Any, ...]]:
    """READ SIDE: one row per (player, innings) in which the player batted."""
    B = CricketBattingInnings
    stmt = (
        select(
            B.person_id,
            B.match_id,
            B.innings_id,
            M.start_date.label("date"),
            format_expr().label("match_type"),
            Inn.batting_team_id.label("team_id"),
            _opponent_id().label("opponent_id"),
            B.runs,
            B.balls,
            B.fours,
            B.sixes,
            case((B.dismissed, 1), else_=0).label("dismissed"),
        )
        .join(Inn, Inn.id == B.innings_id)
        .join(M, M.id == B.match_id)
        .where(*_match_conditions(f))
    )
    if player_id is not None:
        stmt = stmt.where(B.person_id == player_id)
    if f.team_id is not None:
        stmt = stmt.where(Inn.batting_team_id == f.team_id)
    return stmt


@dataclass(frozen=True)
class BattingInnings:
    match_id: int
    date: date
    match_type: str
    opponent_id: int
    runs: int
    balls: int
    fours: int
    sixes: int
    dismissed: bool


@dataclass
class BattingSummary:
    innings: int = 0
    not_outs: int = 0
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    fifties: int = 0
    hundreds: int = 0
    ducks: int = 0
    highest: int | None = None
    highest_not_out: bool = False

    @property
    def dismissals(self) -> int:
        return self.innings - self.not_outs

    @property
    def average(self) -> float | None:
        return round(self.runs / self.dismissals, 2) if self.dismissals else None

    @property
    def strike_rate(self) -> float | None:
        return round(self.runs * 100 / self.balls, 2) if self.balls else None

    @property
    def highest_score(self) -> str | None:
        if self.highest is None:
            return None
        return f"{self.highest}{'*' if self.highest_not_out else ''}"


def summarize_batting(rows: Iterable[BattingInnings]) -> BattingSummary:
    s = BattingSummary()
    for r in rows:
        s.innings += 1
        s.not_outs += not r.dismissed
        s.runs += r.runs
        s.balls += r.balls
        s.fours += r.fours
        s.sixes += r.sixes
        s.hundreds += r.runs >= 100
        s.fifties += 50 <= r.runs < 100
        s.ducks += r.runs == 0 and r.dismissed
        # Highest score: a not-out score beats the same score dismissed (shown with *).
        if s.highest is None or r.runs > s.highest:
            s.highest, s.highest_not_out = r.runs, not r.dismissed
        elif r.runs == s.highest and not r.dismissed:
            s.highest_not_out = True
    return s


# --------------------------------------------------------------------------- bowling


def bowling_from_deliveries(match_id: int) -> Select[*tuple[Any, ...]]:
    """WRITE SIDE: bowling rows of one match, computed from its deliveries."""
    credited = (
        select(W.delivery_id, func.count().label("w"))
        .where(W.kind.in_(BOWLER_WICKET_KINDS))
        .group_by(W.delivery_id)
        .subquery("credited")
    )
    legal = case((and_(D.extras_wides == 0, D.extras_noballs == 0), 1), else_=0)
    return (
        select(
            D.innings_id,
            D.bowler_id.label("person_id"),
            func.sum(legal).label("balls"),
            func.sum(D.runs_batter + D.extras_wides + D.extras_noballs).label("runs"),
            func.coalesce(func.sum(credited.c.w), 0).label("wickets"),
            func.sum(D.extras_wides).label("wides"),
            func.sum(D.extras_noballs).label("noballs"),
        )
        .join(Inn, Inn.id == D.innings_id)
        .outerjoin(credited, credited.c.delivery_id == D.id)
        .where(Inn.match_id == match_id)
        .group_by(D.innings_id, D.bowler_id)
    )


def maidens_for_match(db: Session, match_id: int) -> dict[tuple[int, int], int]:
    """(innings_id, bowler_id) -> maidens: complete overs by one bowler conceding nothing."""
    legal = case((and_(D.extras_wides == 0, D.extras_noballs == 0), 1), else_=0)
    overs = (
        select(D.innings_id, func.min(D.bowler_id).label("bowler_id"))
        .join(Inn, Inn.id == D.innings_id)
        .join(M, M.id == Inn.match_id)
        .where(Inn.match_id == match_id)
        .group_by(D.innings_id, D.over_number, M.balls_per_over)
        .having(
            func.count(distinct(D.bowler_id)) == 1,
            func.sum(legal) == M.balls_per_over,
            func.sum(D.runs_batter + D.extras_wides + D.extras_noballs) == 0,
        )
        .subquery()
    )
    rows = db.execute(
        select(overs.c.innings_id, overs.c.bowler_id, func.count()).group_by(
            overs.c.innings_id, overs.c.bowler_id
        )
    )
    return {(innings_id, bowler_id): n for innings_id, bowler_id, n in rows}


def refresh_match_stats(db: Session, match_id: int) -> None:
    """Rebuild the summary rows of one match from its deliveries (call after importing it)."""
    db.execute(delete(CricketBattingInnings).where(CricketBattingInnings.match_id == match_id))
    db.execute(delete(CricketBowlingInnings).where(CricketBowlingInnings.match_id == match_id))
    batting = [
        {
            "match_id": match_id,
            "innings_id": r.innings_id,
            "person_id": r.person_id,
            "runs": int(r.runs),
            "balls": int(r.balls),
            "fours": int(r.fours),
            "sixes": int(r.sixes),
            "dismissed": bool(r.dismissed),
        }
        for r in db.execute(batting_from_deliveries(match_id))
    ]
    maidens = maidens_for_match(db, match_id)
    bowling = [
        {
            "match_id": match_id,
            "innings_id": r.innings_id,
            "person_id": r.person_id,
            "balls": int(r.balls),
            "runs": int(r.runs),
            "wickets": int(r.wickets),
            "wides": int(r.wides),
            "noballs": int(r.noballs),
            "maidens": maidens.get((r.innings_id, r.person_id), 0),
        }
        for r in db.execute(bowling_from_deliveries(match_id))
    ]
    if batting:
        db.execute(insert(CricketBattingInnings), batting)
    if bowling:
        db.execute(insert(CricketBowlingInnings), bowling)


def bowling_innings_query(
    f: StatsFilters, player_id: int | None = None
) -> Select[*tuple[Any, ...]]:
    """READ SIDE: one row per (bowler, innings) in which the player bowled."""
    B = CricketBowlingInnings
    stmt = (
        select(
            B.person_id,
            B.match_id,
            B.innings_id,
            M.start_date.label("date"),
            format_expr().label("match_type"),
            M.balls_per_over.label("balls_per_over"),
            Inn.batting_team_id.label("opponent_id"),
            B.balls,
            B.runs,
            B.wickets,
            B.maidens,
            B.wides,
            B.noballs,
        )
        .join(Inn, Inn.id == B.innings_id)
        .join(M, M.id == B.match_id)
        .where(*_match_conditions(f))
    )
    if player_id is not None:
        stmt = stmt.where(B.person_id == player_id)
    if f.team_id is not None:
        stmt = stmt.where(_opponent_id() == f.team_id)
    return stmt


@dataclass(frozen=True)
class BowlingInnings:
    match_id: int
    date: date
    match_type: str
    opponent_id: int
    balls_per_over: int
    balls: int
    runs: int
    wickets: int
    maidens: int = 0


@dataclass
class BowlingSummary:
    innings: int = 0
    balls: int = 0
    runs: int = 0
    wickets: int = 0
    maidens: int = 0
    four_wickets: int = 0
    five_wickets: int = 0
    overs_float: float = 0.0  # sum of balls / balls_per_over (handles 8-ball overs)
    all_six_ball: bool = True
    best_wickets: int | None = None
    best_runs: int | None = None

    @property
    def overs(self) -> str | None:
        if not self.all_six_ball:
            return None  # mixed over lengths: show balls instead
        return f"{self.balls // 6}.{self.balls % 6}"

    @property
    def average(self) -> float | None:
        return round(self.runs / self.wickets, 2) if self.wickets else None

    @property
    def economy(self) -> float | None:
        return round(self.runs / self.overs_float, 2) if self.overs_float else None

    @property
    def strike_rate(self) -> float | None:
        return round(self.balls / self.wickets, 2) if self.wickets else None

    @property
    def best(self) -> str | None:
        if self.best_wickets is None:
            return None
        return f"{self.best_wickets}/{self.best_runs}"


def summarize_bowling(rows: Iterable[BowlingInnings]) -> BowlingSummary:
    s = BowlingSummary()
    for r in rows:
        s.innings += 1
        s.balls += r.balls
        s.runs += r.runs
        s.wickets += r.wickets
        s.maidens += r.maidens
        s.four_wickets += r.wickets == 4
        s.five_wickets += r.wickets >= 5
        s.overs_float += r.balls / r.balls_per_over
        s.all_six_ball = s.all_six_ball and r.balls_per_over == 6
        if (
            s.best_wickets is None
            or r.wickets > s.best_wickets
            or (r.wickets == s.best_wickets and s.best_runs is not None and r.runs < s.best_runs)
        ):
            s.best_wickets, s.best_runs = r.wickets, r.runs
    return s


# --------------------------------------------------------------------------- loaders


def player_batting_innings(db: Session, player_id: int, f: StatsFilters) -> list[BattingInnings]:
    q = batting_innings_query(f, player_id).subquery()
    rows = db.execute(select(q).order_by(q.c.date, q.c.innings_id)).mappings()
    return [
        BattingInnings(
            match_id=r["match_id"],
            date=r["date"],
            match_type=r["match_type"],
            opponent_id=r["opponent_id"],
            runs=int(r["runs"]),
            balls=int(r["balls"]),
            fours=int(r["fours"]),
            sixes=int(r["sixes"]),
            dismissed=bool(r["dismissed"]),
        )
        for r in rows
    ]


def player_bowling_innings(db: Session, player_id: int, f: StatsFilters) -> list[BowlingInnings]:
    q = bowling_innings_query(f, player_id).subquery()
    rows = db.execute(select(q).order_by(q.c.date, q.c.innings_id)).mappings()
    return [
        BowlingInnings(
            match_id=r["match_id"],
            date=r["date"],
            match_type=r["match_type"],
            opponent_id=r["opponent_id"],
            balls_per_over=int(r["balls_per_over"]),
            balls=int(r["balls"]),
            runs=int(r["runs"]),
            wickets=int(r["wickets"]),
            maidens=int(r["maidens"]),
        )
        for r in rows
    ]


def matches_by_format(db: Session, player_id: int, f: StatsFilters) -> dict[str, int]:
    fmt = format_expr()
    stmt = (
        select(fmt, func.count(distinct(M.id)))
        .join(CricketMatchPlayer, CricketMatchPlayer.match_id == M.id)
        .where(CricketMatchPlayer.person_id == player_id)
        .group_by(fmt)
    )
    if f.gender:
        stmt = stmt.where(M.gender == f.gender)
    if f.season:
        stmt = stmt.where(M.season == f.season)
    if f.team_id is not None:
        stmt = stmt.where(CricketMatchPlayer.team_id == f.team_id)
    counts = {mt: n for mt, n in db.execute(stmt)}
    if "T20I" in counts:  # "T20" = all T20 matches, internationals included
        counts["T20"] = counts.get("T20", 0) + counts["T20I"]
    return counts


def group_by_format[T: (BattingInnings, BowlingInnings, FieldingMatch)](
    rows: Iterable[T],
) -> dict[str, list[T]]:
    """Rows per format; T20I rows are counted in "T20" (all T20s) as well."""
    out: dict[str, list[T]] = defaultdict(list)
    for r in rows:
        out[r.match_type].append(r)
        if r.match_type == "T20I":
            out["T20"].append(r)
    return out


# --------------------------------------------------------------------------- fielding


@dataclass(frozen=True)
class FieldingMatch:
    match_id: int
    match_type: str
    catches: int
    stumpings: int
    run_outs: int


def player_fielding(db: Session, player_id: int, f: StatsFilters) -> list[FieldingMatch]:
    """Catches, stumpings and run-outs per match in which the player took any."""
    fielder_rows = (
        select(
            Inn.match_id.label("match_id"),
            W.kind.label("kind"),
        )
        .select_from(WF)
        .join(W, W.id == WF.wicket_id)
        .join(D, D.id == W.delivery_id)
        .join(Inn, Inn.id == D.innings_id)
        .where(WF.person_id == player_id, WF.is_substitute.is_(False))
    )
    caught_and_bowled = (
        select(Inn.match_id.label("match_id"), W.kind.label("kind"))
        .select_from(W)
        .join(D, D.id == W.delivery_id)
        .join(Inn, Inn.id == D.innings_id)
        .where(D.bowler_id == player_id, W.kind == "caught and bowled")
    )
    # UNION ALL: two catches in one match are two rows, not one.
    events = fielder_rows.union_all(caught_and_bowled).subquery()
    fmt = format_expr()
    stmt = (
        select(
            events.c.match_id,
            fmt.label("match_type"),
            func.sum(case((events.c.kind.in_(("caught", "caught and bowled")), 1), else_=0)),
            func.sum(case((events.c.kind == "stumped", 1), else_=0)),
            func.sum(case((events.c.kind == "run out", 1), else_=0)),
        )
        .join(M, M.id == events.c.match_id)
        .group_by(events.c.match_id, fmt)
    )
    if f.match_type:
        stmt = stmt.where(format_condition(f.match_type))
    if f.gender:
        stmt = stmt.where(M.gender == f.gender)
    if f.season:
        stmt = stmt.where(M.season == f.season)
    if f.venue_id is not None:
        stmt = stmt.where(M.venue_id == f.venue_id)
    if f.team_id is not None:
        stmt = stmt.where(
            M.id.in_(
                select(CricketMatchPlayer.match_id).where(
                    CricketMatchPlayer.person_id == player_id,
                    CricketMatchPlayer.team_id == f.team_id,
                )
            )
        )
    return [
        FieldingMatch(
            match_id=m, match_type=mt, catches=int(c), stumpings=int(st), run_outs=int(ro)
        )
        for m, mt, c, st, ro in db.execute(stmt)
    ]


# --------------------------------------------------------------------------- leaderboards

BATTING_SORTS = ("runs", "average", "strike_rate", "sixes", "hundreds")
BOWLING_SORTS = ("wickets", "average", "economy", "strike_rate", "five_wickets")


def batting_leaders_query(
    f: StatsFilters, sort: str, min_innings: int, limit: int
) -> Select[*tuple[Any, ...]]:
    q = batting_innings_query(f).subquery()
    runs = func.sum(q.c.runs)
    balls = func.sum(q.c.balls)
    dismissals = func.sum(q.c.dismissed)
    cols = {
        "runs": runs,
        "average": runs * 1.0 / func.nullif(dismissals, 0),
        "strike_rate": runs * 100.0 / func.nullif(balls, 0),
        "sixes": func.sum(q.c.sixes),
        "hundreds": func.sum(case((q.c.runs >= 100, 1), else_=0)),
    }
    return (
        select(
            q.c.person_id,
            func.count().label("innings"),
            runs.label("runs"),
            balls.label("balls"),
            dismissals.label("dismissals"),
            func.max(q.c.runs).label("highest"),
            func.sum(q.c.fours).label("fours"),
            func.sum(q.c.sixes).label("sixes"),
            func.sum(case((q.c.runs >= 100, 1), else_=0)).label("hundreds"),
            func.sum(case((and_(q.c.runs >= 50, q.c.runs < 100), 1), else_=0)).label("fifties"),
        )
        .group_by(q.c.person_id)
        .having(func.count() >= min_innings)
        .order_by(cols[sort].desc().nulls_last(), runs.desc(), q.c.person_id)
        .limit(limit)
    )


def bowling_leaders_query(
    f: StatsFilters, sort: str, min_innings: int, limit: int
) -> Select[*tuple[Any, ...]]:
    q = bowling_innings_query(f).subquery()
    runs = func.sum(q.c.runs)
    balls = func.sum(q.c.balls)
    wickets = func.sum(q.c.wickets)
    overs = func.sum(q.c.balls * 1.0 / q.c.balls_per_over)
    # Lower is better for average / economy / strike rate.
    order = {
        "wickets": wickets.desc(),
        "average": (runs * 1.0 / func.nullif(wickets, 0)).asc().nulls_last(),
        "economy": (runs / func.nullif(overs, 0)).asc().nulls_last(),
        "strike_rate": (balls * 1.0 / func.nullif(wickets, 0)).asc().nulls_last(),
        "five_wickets": func.sum(case((q.c.wickets >= 5, 1), else_=0)).desc(),
    }
    return (
        select(
            q.c.person_id,
            func.count().label("innings"),
            balls.label("balls"),
            runs.label("runs"),
            wickets.label("wickets"),
            overs.label("overs_float"),
            func.min(q.c.balls_per_over).label("min_bpo"),
            func.max(q.c.balls_per_over).label("max_bpo"),
            func.sum(case((q.c.wickets >= 5, 1), else_=0)).label("five_wickets"),
        )
        .group_by(q.c.person_id)
        .having(func.count() >= min_innings)
        .order_by(order[sort], wickets.desc(), q.c.person_id)
        .limit(limit)
    )
