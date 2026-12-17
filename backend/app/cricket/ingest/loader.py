"""Write one validated Cricsheet match into the database.

Idempotent: re-importing the same file is a no-op; a newer `meta.revision` replaces the
stored match (Cricsheet occasionally corrects old matches). Each match is written in its
own transaction by the caller, so one bad file never leaves half a match behind.
"""

import enum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cricket.ingest.schema import MatchFile
from app.cricket.models import (
    CricketDelivery,
    CricketInnings,
    CricketMatch,
    CricketMatchPlayer,
    CricketWicket,
    CricketWicketFielder,
)
from app.cricket.stats import refresh_match_stats
from app.shared.models import DataKind, DataSource, Person, Team, Venue

SOURCE_SLUG = "cricsheet"


class LoadResult(enum.StrEnum):
    INSERTED = "inserted"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


def get_or_create_source(db: Session) -> DataSource:
    source = db.scalars(select(DataSource).where(DataSource.slug == SOURCE_SLUG)).one_or_none()
    if source is None:
        source = DataSource(
            slug=SOURCE_SLUG,
            name="Cricsheet",
            kind=DataKind.HISTORICAL,
            url="https://cricsheet.org",
            licence="Open Data Commons Attribution License (ODC-BY 1.0)",
            attribution=(
                "Ball-by-ball data from Cricsheet (https://cricsheet.org), licensed under the "
                "Open Data Commons Attribution License "
                "(https://opendatacommons.org/licenses/by/1-0/). "
                "Converted by MatchIQ into a relational form; statistics are derived from it."
            ),
        )
        db.add(source)
        db.flush()
    return source


class Resolver:
    """Finds or creates people/teams/venues, caching ids for the whole import run."""

    def __init__(self, db: Session, source: DataSource) -> None:
        self.db = db
        self.source = source
        self._people: dict[str, int] = {}
        self._teams: dict[tuple[str, str], int] = {}

    def person(self, external_id: str, name: str) -> int:
        if external_id not in self._people:
            row = self.db.scalars(
                select(Person).where(
                    Person.data_source_id == self.source.id, Person.external_id == external_id
                )
            ).one_or_none()
            if row is None:
                row = Person(data_source_id=self.source.id, external_id=external_id, name=name)
                self.db.add(row)
                self.db.flush()
            self._people[external_id] = row.id
        return self._people[external_id]

    def team(self, name: str, gender: str) -> int:
        key = (name, gender)
        if key not in self._teams:
            row = self.db.scalars(
                select(Team).where(
                    Team.sport == "cricket", Team.name == name, Team.gender == gender
                )
            ).one_or_none()
            if row is None:
                row = Team(sport="cricket", name=name, gender=gender)
                self.db.add(row)
                self.db.flush()
            self._teams[key] = row.id
        return self._teams[key]

    def venue(self, external_id: str, name: str, city: str | None) -> int:
        row = self.db.scalars(
            select(Venue).where(
                Venue.data_source_id == self.source.id, Venue.external_id == external_id
            )
        ).one_or_none()
        if row is None:
            row = Venue(
                data_source_id=self.source.id, external_id=external_id, name=name, city=city
            )
            self.db.add(row)
            self.db.flush()
        return row.id


def load_match(db: Session, resolver: Resolver, external_id: str, data: MatchFile) -> LoadResult:
    existing = db.scalars(
        select(CricketMatch).where(
            CricketMatch.data_source_id == resolver.source.id,
            CricketMatch.external_id == external_id,
        )
    ).one_or_none()
    result = LoadResult.INSERTED
    if existing is not None:
        if existing.source_revision >= data.meta.revision:
            return LoadResult.UNCHANGED
        db.delete(existing)
        db.flush()
        result = LoadResult.UPDATED

    info = data.info
    registry = info.registry.people

    def pid(name: str) -> int:
        return resolver.person(registry[name], name)

    def tid(name: str) -> int:
        return resolver.team(name, info.gender)

    venue_id = None
    if info.venue is not None and info.venue in info.registry.venues:
        venue_id = resolver.venue(info.registry.venues[info.venue], info.venue, info.city)

    outcome = info.outcome
    by = outcome.by
    match = CricketMatch(
        data_source_id=resolver.source.id,
        external_id=external_id,
        source_revision=data.meta.revision,
        match_type=info.match_type,
        gender=info.gender,
        team_type=info.team_type,
        season=str(info.season),
        start_date=min(info.dates),
        end_date=max(info.dates),
        event_name=info.event.name if info.event else None,
        event_match_number=info.event.match_number if info.event else None,
        venue_id=venue_id,
        balls_per_over=info.balls_per_over,
        scheduled_overs=info.overs,
        team1_id=tid(info.teams[0]),
        team2_id=tid(info.teams[1]),
        toss_winner_id=tid(info.toss.winner),
        toss_decision=info.toss.decision,
        winner_id=tid(outcome.winner) if outcome.winner else None,
        result=outcome.result,
        win_by_runs=by.runs if by else None,
        win_by_wickets=by.wickets if by else None,
        win_by_innings=bool(by and by.innings),
        method=outcome.method,
        super_over_winner_id=tid(outcome.eliminator) if outcome.eliminator else None,
    )

    for team_name, names in info.players.items():
        for order, name in enumerate(names, start=1):
            match.players.append(
                CricketMatchPlayer(person_id=pid(name), team_id=tid(team_name), list_order=order)
            )

    for number, inn in enumerate(data.innings, start=1):
        innings = CricketInnings(
            number=number,
            batting_team_id=tid(inn.team),
            is_super_over=inn.super_over,
            declared=inn.declared,
            forfeited=inn.forfeited,
            target_runs=inn.target.runs if inn.target else None,
            target_overs=inn.target.overs if inn.target else None,
            penalty_runs_pre=inn.penalty_runs.pre,
            penalty_runs_post=inn.penalty_runs.post,
        )
        for over in inn.overs:
            for seq, d in enumerate(over.deliveries, start=1):
                delivery = CricketDelivery(
                    over_number=over.over,
                    ball_in_over=seq,
                    batter_id=pid(d.batter),
                    non_striker_id=pid(d.non_striker),
                    bowler_id=pid(d.bowler),
                    runs_batter=d.runs.batter,
                    runs_total=d.runs.total,
                    non_boundary=d.runs.non_boundary,
                    extras_wides=d.extras.wides,
                    extras_noballs=d.extras.noballs,
                    extras_byes=d.extras.byes,
                    extras_legbyes=d.extras.legbyes,
                    extras_penalty=d.extras.penalty,
                )
                for w in d.wickets:
                    wicket = CricketWicket(player_out_id=pid(w.player_out), kind=w.kind)
                    for f in w.fielders:
                        fielder_pid = pid(f.name) if f.name and f.name in registry else None
                        wicket.fielders.append(
                            CricketWicketFielder(
                                person_id=fielder_pid, name=f.name, is_substitute=f.substitute
                            )
                        )
                    delivery.wickets.append(wicket)
                innings.deliveries.append(delivery)
        match.innings.append(innings)

    db.add(match)
    db.flush()
    refresh_match_stats(db, match.id)  # keep the summary tables in step with deliveries
    return result
