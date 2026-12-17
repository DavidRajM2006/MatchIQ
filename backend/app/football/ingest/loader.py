"""Load validated StatsBomb files into the database.

One match = one transaction (the caller commits). Re-importing a match whose
`last_updated` stamp is unchanged does nothing; a changed stamp replaces the match.
A match whose events don't add up to its official score is rejected (ValueError) rather
than stored, so every figure MatchIQ shows is consistent with the result.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.football.ingest.schema import CompetitionSeason, Event, Match, TeamLineup
from app.football.models import (
    FootballCompetition,
    FootballEvent,
    FootballLineupPlayer,
    FootballMatch,
    FootballPass,
    FootballSeason,
    FootballShot,
)
from app.shared.models import DataKind, DataSource, Person, Team, Venue

SOURCE_SLUG = "statsbomb"
SHOOTOUT = 5

Result = Literal["inserted", "updated", "unchanged"]


def get_or_create_source(db: Session) -> DataSource:
    source = db.scalars(select(DataSource).where(DataSource.slug == SOURCE_SLUG)).one_or_none()
    if source is None:
        source = DataSource(
            slug=SOURCE_SLUG,
            name="StatsBomb Open Data",
            kind=DataKind.HISTORICAL,
            url="https://github.com/statsbomb/open-data",
            licence="StatsBomb Public Data User Agreement",
            attribution=(
                "Football data provided by StatsBomb (StatsBomb Open Data). Used for "
                "non-commercial analysis under the StatsBomb Public Data User Agreement; "
                "the raw data is not redistributed."
            ),
        )
        db.add(source)
        db.flush()
    return source


@dataclass
class Resolver:
    """Finds or creates competitions, seasons, people, teams and venues (cached per run)."""

    db: Session
    source: DataSource
    _people: dict[int, int] = field(default_factory=dict)
    _teams: dict[tuple[str, str], int] = field(default_factory=dict)
    _venues: dict[int, int] = field(default_factory=dict)
    _seasons: dict[tuple[int, int], int] = field(default_factory=dict)

    def season(self, cs: CompetitionSeason) -> int:
        key = (cs.competition_id, cs.season_id)
        if key in self._seasons:
            return self._seasons[key]
        comp = self.db.scalars(
            select(FootballCompetition).where(
                FootballCompetition.data_source_id == self.source.id,
                FootballCompetition.external_id == str(cs.competition_id),
            )
        ).one_or_none()
        if comp is None:
            comp = FootballCompetition(
                data_source_id=self.source.id,
                external_id=str(cs.competition_id),
                name=cs.competition_name,
                country=cs.country_name,
                gender=cs.competition_gender,
                is_international=cs.competition_international,
                is_youth=cs.competition_youth,
            )
            self.db.add(comp)
            self.db.flush()
        season = self.db.scalars(
            select(FootballSeason).where(
                FootballSeason.competition_id == comp.id,
                FootballSeason.external_id == str(cs.season_id),
            )
        ).one_or_none()
        if season is None:
            season = FootballSeason(
                competition_id=comp.id, external_id=str(cs.season_id), name=cs.season_name
            )
            self.db.add(season)
            self.db.flush()
        self._seasons[key] = season.id
        return season.id

    def person(self, external_id: int, name: str) -> int:
        if external_id not in self._people:
            row = self.db.scalars(
                select(Person).where(
                    Person.data_source_id == self.source.id, Person.external_id == str(external_id)
                )
            ).one_or_none()
            if row is None:
                row = Person(data_source_id=self.source.id, external_id=str(external_id), name=name)
                self.db.add(row)
                self.db.flush()
            self._people[external_id] = row.id
        return self._people[external_id]

    def team(self, name: str, gender: str) -> int:
        key = (name, gender)
        if key not in self._teams:
            row = self.db.scalars(
                select(Team).where(
                    Team.sport == "football", Team.name == name, Team.gender == gender
                )
            ).one_or_none()
            if row is None:
                row = Team(sport="football", name=name, gender=gender)
                self.db.add(row)
                self.db.flush()
            self._teams[key] = row.id
        return self._teams[key]

    def venue(self, external_id: int, name: str) -> int:
        if external_id not in self._venues:
            row = self.db.scalars(
                select(Venue).where(
                    Venue.data_source_id == self.source.id, Venue.external_id == str(external_id)
                )
            ).one_or_none()
            if row is None:
                row = Venue(
                    data_source_id=self.source.id,
                    external_id=str(external_id),
                    name=name,
                    city=None,
                )
                self.db.add(row)
                self.db.flush()
            self._venues[external_id] = row.id
        return self._venues[external_id]


# --------------------------------------------------------------------------- checks


def goals_from_events(events: list[Event]) -> tuple[Counter[str], Counter[str]]:
    """(goals by team name excluding shoot-outs, shoot-out goals by team name)."""
    goals: Counter[str] = Counter()
    shootout: Counter[str] = Counter()
    for e in events:
        if e.type.name == "Shot" and e.shot is not None and e.shot.outcome.name == "Goal":
            (shootout if e.period == SHOOTOUT else goals)[e.team.name] += 1
        elif e.type.name == "Own Goal For" and e.period != SHOOTOUT:
            goals[e.team.name] += 1  # "For" belongs to the team that benefits
    return goals, shootout


def check_score(match: Match, events: list[Event]) -> None:
    goals, _ = goals_from_events(events)
    home, away = goals[match.home_team.name], goals[match.away_team.name]
    if (home, away) != (match.home_score, match.away_score):
        raise ValueError(
            f"events add up to {home}-{away} but the official score is "
            f"{match.home_score}-{match.away_score}"
        )


def _clock(mmss: str) -> int:
    minutes, seconds = mmss.split(":")
    return int(minutes) * 60 + int(seconds)


def minutes_played(
    player_spells: list[tuple[str | None, str | None]], match_end: int
) -> int | None:
    """Sum of position spells on the match clock (a spell with no end lasts to full time)."""
    if not player_spells:
        return None
    total = 0
    for start, end in player_spells:
        begin = _clock(start) if start else 0
        total += max(0, (_clock(end) if end else match_end) - begin)
    return round(total / 60)


# --------------------------------------------------------------------------- loading


def _detail_key(type_name: str) -> str:
    special = {"Goal Keeper": "goalkeeper", "50/50": "50_50", "Ball Receipt*": "ball_receipt"}
    return special.get(type_name, type_name.lower().replace(" ", "_"))


def _outcome_and_end(e: Event) -> tuple[str | None, list[float] | None]:
    if e.shot is not None:
        return e.shot.outcome.name, e.shot.end_location
    if e.pass_ is not None:
        return (e.pass_.outcome.name if e.pass_.outcome else None), e.pass_.end_location
    detail = e.details.get(_detail_key(e.type.name))
    if isinstance(detail, dict):
        outcome = detail.get("outcome")
        name = outcome.get("name") if isinstance(outcome, dict) else None
        end = detail.get("end_location")
        return name, end if isinstance(end, list) and len(end) >= 2 else None
    return None, None


def load_match(
    db: Session,
    r: Resolver,
    cs: CompetitionSeason,
    match: Match,
    lineups: list[TeamLineup],
    events: list[Event],
) -> Result:
    existing = db.scalars(
        select(FootballMatch).where(
            FootballMatch.data_source_id == r.source.id,
            FootballMatch.external_id == str(match.match_id),
        )
    ).one_or_none()
    if existing is not None and existing.source_updated == match.last_updated:
        return "unchanged"
    check_score(match, events)  # raises before anything is written

    gender = match.home_team.gender or cs.competition_gender
    team_ids = {t.name: r.team(t.name, gender) for t in (match.home_team, match.away_team)}
    for lineup in lineups:
        if lineup.team_name not in team_ids:
            raise ValueError(f"lineup for unknown team {lineup.team_name!r}")

    result: Result = "inserted"
    if existing is not None:
        db.execute(delete(FootballMatch).where(FootballMatch.id == existing.id))
        db.flush()
        result = "updated"

    _, shootout = goals_from_events(events)
    had_shootout = any(e.period == SHOOTOUT for e in events)
    fm = FootballMatch(
        data_source_id=r.source.id,
        external_id=str(match.match_id),
        source_updated=match.last_updated,
        season_id=r.season(cs),
        match_date=match.match_date,
        kick_off=match.kick_off,
        stage=match.competition_stage.name if match.competition_stage else None,
        match_week=match.match_week,
        home_team_id=team_ids[match.home_team.name],
        away_team_id=team_ids[match.away_team.name],
        home_score=match.home_score,
        away_score=match.away_score,
        home_penalties=shootout[match.home_team.name] if had_shootout else None,
        away_penalties=shootout[match.away_team.name] if had_shootout else None,
        venue_id=r.venue(match.stadium.id, match.stadium.name) if match.stadium else None,
        referee=match.referee.name if match.referee else None,
        data_version=match.metadata.data_version if match.metadata else None,
    )
    db.add(fm)
    db.flush()

    regular = [e for e in events if e.period != SHOOTOUT]
    match_end = max((e.minute * 60 + e.second for e in regular), default=90 * 60)
    lineup_rows = []
    for lineup in lineups:
        for p in lineup.lineup:
            spells = [(s.from_, s.to) for s in p.positions]
            lineup_rows.append(
                {
                    "match_id": fm.id,
                    "person_id": r.person(p.player_id, p.player_name),
                    "team_id": team_ids[lineup.team_name],
                    "jersey_number": p.jersey_number,
                    "started": bool(p.positions) and p.positions[0].start_reason == "Starting XI",
                    "position": p.positions[0].position if p.positions else None,
                    "minutes": minutes_played(spells, match_end),
                }
            )
    if lineup_rows:
        db.execute(insert(FootballLineupPlayer), lineup_rows)

    event_rows: list[dict[str, Any]] = []
    shot_rows: list[dict[str, Any]] = []
    pass_rows: list[dict[str, Any]] = []
    for e in events:
        team_id = team_ids.get(e.team.name)
        possession_team_id = team_ids.get(e.possession_team.name)
        if team_id is None or possession_team_id is None:
            raise ValueError(f"event {e.id} names a team that is not in the match")
        outcome, end = _outcome_and_end(e)
        event_rows.append(
            {
                "match_id": fm.id,
                "idx": e.index,
                "external_id": e.id,
                "period": e.period,
                "minute": e.minute,
                "second": e.second,
                "type": e.type.name,
                "team_id": team_id,
                "person_id": r.person(e.player.id, e.player.name) if e.player else None,
                "possession": e.possession,
                "possession_team_id": possession_team_id,
                "play_pattern": e.play_pattern.name if e.play_pattern else None,
                "x": e.location[0] if e.location else None,
                "y": e.location[1] if e.location else None,
                "end_x": end[0] if end else None,
                "end_y": end[1] if end else None,
                "outcome": outcome,
                "under_pressure": e.under_pressure,
                "duration": e.duration,
            }
        )
        if e.shot is not None:
            s = e.shot
            shot_rows.append(
                {
                    "match_id": fm.id,
                    "idx": e.index,
                    "xg": s.statsbomb_xg,
                    "outcome": s.outcome.name,
                    "body_part": s.body_part.name if s.body_part else None,
                    "technique": s.technique.name if s.technique else None,
                    "shot_type": s.type.name if s.type else None,
                    "end_z": s.end_location[2]
                    if s.end_location and len(s.end_location) > 2
                    else None,
                    "first_time": s.first_time,
                }
            )
        if e.pass_ is not None:
            pa = e.pass_
            pass_rows.append(
                {
                    "match_id": fm.id,
                    "idx": e.index,
                    "recipient_id": r.person(pa.recipient.id, pa.recipient.name)
                    if pa.recipient
                    else None,
                    "length": pa.length,
                    "height": pa.height.name if pa.height else None,
                    "pass_type": pa.type.name if pa.type else None,
                    "body_part": pa.body_part.name if pa.body_part else None,
                    "completed": pa.outcome is None,
                    "is_cross": pa.cross,
                    "is_shot_assist": pa.shot_assist,
                    "is_goal_assist": pa.goal_assist,
                }
            )
    if event_rows:
        db.execute(insert(FootballEvent), event_rows)
    if shot_rows:
        db.execute(insert(FootballShot), shot_rows)
    if pass_rows:
        db.execute(insert(FootballPass), pass_rows)
    return result
