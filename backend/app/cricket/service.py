"""Turns database rows into API responses. Routers stay thin; rules live here."""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.cricket import repository as repo
from app.cricket.models import CricketMatch
from app.cricket.schemas import (
    BattingEntry,
    BowlingEntry,
    ExtrasBreakdown,
    FallOfWicketEntry,
    InningsScorecard,
    MatchDetail,
    MatchSummary,
    Outcome,
    PartnershipEntry,
    PlayerRef,
    Scorecard,
    SourceRef,
    Squad,
    TeamRef,
    VenueRef,
)
from app.cricket.scorecard import build_innings_card
from app.shared.models import Team, Venue


def _team(t: Team) -> TeamRef:
    return TeamRef(id=t.id, name=t.name)


def outcome_summary(m: CricketMatch, teams: dict[int, Team]) -> str:
    """Human-readable result, built only from stored fields (never invented)."""
    if m.winner_id is not None:
        name = teams[m.winner_id].name
        if m.win_by_innings and m.win_by_runs is not None:
            text = f"{name} won by an innings and {m.win_by_runs} run{'s' * (m.win_by_runs != 1)}"
        elif m.win_by_runs is not None:
            text = f"{name} won by {m.win_by_runs} run{'s' * (m.win_by_runs != 1)}"
        elif m.win_by_wickets is not None:
            text = f"{name} won by {m.win_by_wickets} wicket{'s' * (m.win_by_wickets != 1)}"
        else:
            text = f"{name} won"
    elif m.result == "draw":
        text = "Match drawn"
    elif m.result == "tie":
        text = "Match tied"
        if m.super_over_winner_id is not None:
            text += f" ({teams[m.super_over_winner_id].name} won the super over)"
    elif m.result == "no result":
        text = "No result"
    else:
        text = "Result not recorded"
    if m.method:
        text += f" ({m.method} method)"
    return text


def _team_ids(m: CricketMatch) -> set[int]:
    ids = {m.team1_id, m.team2_id, m.toss_winner_id}
    ids.update(i for i in (m.winner_id, m.super_over_winner_id) if i is not None)
    return ids


def _summary_fields(m: CricketMatch, teams: dict[int, Team], venues: dict[int, Venue]) -> dict:  # type: ignore[type-arg]
    v = venues.get(m.venue_id) if m.venue_id else None
    return {
        "id": m.id,
        "match_type": m.match_type,
        "gender": m.gender,
        "team_type": m.team_type,
        "season": m.season,
        "start_date": m.start_date,
        "end_date": m.end_date,
        "event_name": m.event_name,
        "teams": [_team(teams[m.team1_id]), _team(teams[m.team2_id])],
        "venue": VenueRef(id=v.id, name=v.name, city=v.city) if v else None,
        "outcome": Outcome(
            winner=_team(teams[m.winner_id]) if m.winner_id else None,
            result=m.result,
            win_by_runs=m.win_by_runs,
            win_by_wickets=m.win_by_wickets,
            win_by_innings=m.win_by_innings,
            method=m.method,
            super_over_winner=_team(teams[m.super_over_winner_id])
            if m.super_over_winner_id
            else None,
            summary=outcome_summary(m, teams),
        ),
    }


def summarize_matches(db: Session, matches: Sequence[CricketMatch]) -> list[MatchSummary]:
    teams = repo.teams_by_id(db, set().union(*(_team_ids(m) for m in matches)))
    venues = repo.venues_by_id(db, {m.venue_id for m in matches if m.venue_id})
    return [MatchSummary(**_summary_fields(m, teams, venues)) for m in matches]


def _source_ref(db: Session, source_id: int) -> SourceRef:
    s = repo.get_source(db, source_id)
    return SourceRef(slug=s.slug, name=s.name, kind=s.kind, attribution=s.attribution)


def _get_match_or_404(db: Session, match_id: int) -> CricketMatch:
    m = repo.get_match(db, match_id)
    if m is None:
        raise NotFoundError(f"Cricket match {match_id} not found")
    return m


def match_detail(db: Session, match_id: int) -> MatchDetail:
    m = _get_match_or_404(db, match_id)
    teams = repo.teams_by_id(db, _team_ids(m))
    venues = repo.venues_by_id(db, {m.venue_id} if m.venue_id else set())
    squads = repo.squads(db, m.id)
    return MatchDetail(
        **_summary_fields(m, teams, venues),
        event_match_number=m.event_match_number,
        balls_per_over=m.balls_per_over,
        scheduled_overs=m.scheduled_overs,
        toss_winner=_team(teams[m.toss_winner_id]),
        toss_decision=m.toss_decision,
        squads=[
            Squad(
                team=_team(teams[tid]),
                players=[PlayerRef(id=pid, name=name) for pid, name in squads.get(tid, [])],
            )
            for tid in (m.team1_id, m.team2_id)
        ],
        source=_source_ref(db, m.data_source_id),
    )


def scorecard(db: Session, match_id: int) -> Scorecard:
    m = _get_match_or_404(db, match_id)
    teams = repo.teams_by_id(db, _team_ids(m))
    squads = repo.squads(db, m.id)
    ids = {name: pid for players in squads.values() for pid, name in players}
    bpo = m.balls_per_over
    result = []
    for inn in repo.innings_for_match(db, m.id):
        xi = [name for _, name in squads.get(inn.batting_team_id, [])]
        card = build_innings_card(repo.delivery_rows(db, inn.id), xi, bpo)
        inn_penalty = inn.penalty_runs_pre + inn.penalty_runs_post
        result.append(
            InningsScorecard(
                number=inn.number,
                batting_team=_team(teams[inn.batting_team_id]),
                is_super_over=inn.is_super_over,
                declared=inn.declared,
                forfeited=inn.forfeited,
                # Innings-level penalty runs belong to this innings' total (Law 41.17).
                total=card.total + inn_penalty,
                wickets=card.wickets,
                overs=card.overs(bpo),
                target_runs=inn.target_runs,
                penalty_runs_pre=inn.penalty_runs_pre,
                penalty_runs_post=inn.penalty_runs_post,
                extras=ExtrasBreakdown(
                    byes=card.extras.byes,
                    legbyes=card.extras.legbyes,
                    wides=card.extras.wides,
                    noballs=card.extras.noballs,
                    penalty=card.extras.penalty + inn_penalty,
                    total=card.extras.total + inn_penalty,
                ),
                batting=[
                    BattingEntry(
                        player_id=ids.get(b.name),
                        name=b.name,
                        dismissal=b.dismissal,
                        runs=b.runs,
                        balls=b.balls,
                        fours=b.fours,
                        sixes=b.sixes,
                        strike_rate=b.strike_rate,
                    )
                    for b in card.batting
                ],
                did_not_bat=card.did_not_bat,
                partnerships=[
                    PartnershipEntry(
                        wicket=p.wicket,
                        batter1=p.batter1,
                        batter1_id=ids.get(p.batter1),
                        batter1_runs=p.batter1_runs,
                        batter2=p.batter2,
                        batter2_id=ids.get(p.batter2),
                        batter2_runs=p.batter2_runs,
                        runs=p.runs,
                        balls=p.balls,
                        unbroken=not p.ended,
                    )
                    for p in card.partnerships
                ],
                fall_of_wickets=[
                    FallOfWicketEntry(
                        wicket=w.wicket,
                        # penalty runs awarded before the innings are already on the board
                        score=w.score + inn.penalty_runs_pre,
                        player_out=w.player_out,
                        player_out_id=ids.get(w.player_out),
                        overs=f"{w.legal_balls // bpo}.{w.legal_balls % bpo}",
                    )
                    for w in card.fall_of_wickets
                ],
                bowling=[
                    BowlingEntry(
                        player_id=ids.get(b.name),
                        name=b.name,
                        overs=b.overs(bpo),
                        maidens=b.maidens,
                        runs=b.runs,
                        wickets=b.wickets,
                        economy=b.economy(bpo),
                        wides=b.wides,
                        noballs=b.noballs,
                    )
                    for b in card.bowling
                ],
            )
        )
    return Scorecard(match_id=m.id, innings=result, source=_source_ref(db, m.data_source_id))
