"""Load validated StatsBomb files into the database.

One match = one transaction (the caller commits). Re-importing a match whose
`last_updated` stamp is unchanged does nothing; a changed stamp replaces the match.
A match whose events don't add up to its official score is rejected (ValueError) rather
than stored, so every figure MatchIQ shows is consistent with the result.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.football.ingest.schema import (
    Card,
    CompetitionSeason,
    Event,
    Frame360,
    Manager,
    Match,
    TeamLineup,
)
from app.football.models import (
    FootballCard,
    FootballCompetition,
    FootballEvent,
    FootballFrame360,
    FootballLineupPlayer,
    FootballMatch,
    FootballMatchManager,
    FootballPass,
    FootballPlayerMatch,
    FootballPositionSpell,
    FootballSeason,
    FootballShot,
)
from app.football.player_stats import PlayerLine, player_match_lines
from app.shared.models import DataKind, DataSource, Person, PersonAlias, Team, Venue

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
    _aliased: set[int] = field(default_factory=set)  # people whose full name is stored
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

    def person(
        self,
        external_id: int,
        name: str,
        full_name: str | None = None,
        country: str | None = None,
    ) -> int:
        """Find or create a player. Lineups pass the known name, full name and country, and
        update them; events (which only carry the full name) never overwrite them."""
        cached = self._people.get(external_id)
        if cached is not None and full_name is None and country is None:
            return cached
        row = self.db.scalars(
            select(Person).where(
                Person.data_source_id == self.source.id, Person.external_id == str(external_id)
            )
        ).one_or_none()
        if row is None:
            row = Person(data_source_id=self.source.id, external_id=str(external_id), name=name)
            self.db.add(row)
        if full_name is not None or country is not None:  # authoritative (from a lineup)
            row.name = name
            row.full_name = full_name if full_name and full_name != name else None
            row.country = country or row.country
        self.db.flush()
        if row.full_name and row.id not in self._aliased:
            exists = self.db.scalars(
                select(PersonAlias).where(
                    PersonAlias.person_id == row.id, PersonAlias.alias == row.full_name
                )
            ).one_or_none()
            if exists is None:
                self.db.add(PersonAlias(person_id=row.id, alias=row.full_name))
                self.db.flush()
            self._aliased.add(row.id)
        self._people[external_id] = row.id
        return row.id

    def manager(self, m: Manager) -> int:
        """Managers are people too, keyed "manager-<id>" (StatsBomb numbers them apart
        from players)."""
        external_id = f"manager-{m.id}"
        row = self.db.scalars(
            select(Person).where(
                Person.data_source_id == self.source.id, Person.external_id == external_id
            )
        ).one_or_none()
        if row is None:
            row = Person(data_source_id=self.source.id, external_id=external_id, name="")
            self.db.add(row)
        row.name = m.display_name
        row.full_name = m.name if m.name != m.display_name else None
        row.country = m.country.name if m.country else row.country
        self.db.flush()
        return row.id

    def team(self, name: str, gender: str, country: str | None = None) -> int:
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
            if country and row.country != country:
                row.country = country
            self.db.flush()
            self._teams[key] = row.id
        return self._teams[key]

    def venue(self, external_id: int, name: str, country: str | None = None) -> int:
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
            if country and row.country != country:
                row.country = country
            self.db.flush()
            self._venues[external_id] = row.id
        return self._venues[external_id]


# --------------------------------------------------------------------------- checks


def goals_from_events(events: list[Event]) -> tuple[Counter[int], Counter[int]]:
    """(goals by StatsBomb team id excluding shoot-outs, shoot-out goals by team id).

    Teams are matched by id, never by name: the files can disagree on names (the match list
    says "Manchester United W" where the events say "Manchester United", or a club's later
    name, "SC Delhi", where the events still say "Hyderabad")."""
    goals: Counter[int] = Counter()
    shootout: Counter[int] = Counter()
    for e in events:
        if e.type.name == "Shot" and e.shot is not None and e.shot.outcome.name == "Goal":
            (shootout if e.period == SHOOTOUT else goals)[e.team.id] += 1
        elif e.type.name == "Own Goal For" and e.period != SHOOTOUT:
            goals[e.team.id] += 1  # "For" belongs to the team that benefits
    return goals, shootout


def check_score(match: Match, events: list[Event]) -> None:
    goals, _ = goals_from_events(events)
    home, away = goals[match.home_team.id], goals[match.away_team.id]
    if (home, away) != (match.home_score, match.away_score):
        raise ValueError(
            f"events add up to {home}-{away} but the official score is "
            f"{match.home_score}-{match.away_score}"
        )


def _clock(mmss: str) -> int:
    minutes, seconds = mmss.split(":")
    return int(minutes) * 60 + int(seconds)


def card_clock(card: Card, player_id: int, events: list[Event]) -> str | None:
    """The card's time, with the minute repaired when StatsBomb's lineup file cut it short.

    From the 100th minute on those files drop a digit ("113:27" becomes "11:27"). The foul the
    card was given for carries the full minute; without exactly one match, keep the original."""
    start = PERIOD_CLOCK.get(card.period or 1, PERIOD_CLOCK[4])[0]
    if card.time is None or (cut := _clock(card.time)) >= start:
        return card.time
    tens, second = divmod(cut, 60)
    minutes = {
        e.minute
        for e in events
        if e.player is not None
        and e.player.id == player_id
        and e.period == card.period
        and e.second == second
        and e.minute // 10 == tens
        and e.type.name in ("Foul Committed", "Bad Behaviour")
    }
    return f"{minutes.pop()}:{second:02d}" if len(minutes) == 1 else card.time


# Scheduled clock (seconds) at which each period starts and ends.
PERIOD_CLOCK = {
    1: (0, 45 * 60),
    2: (45 * 60, 90 * 60),
    3: (90 * 60, 105 * 60),
    4: (105 * 60, 120 * 60),
}

Spell = tuple[str | None, int | None, str | None, int | None]  # from, from_period, to, to_period


def _period_of(clock: int) -> int:
    """Fallback when the source gives no period: the scheduled period containing the time."""
    for period, (_, end) in PERIOD_CLOCK.items():
        if clock < end:
            return period
    return 4


def _nominal(clock: int, period: int | None) -> int:
    """Position on the scheduled 90/120-minute clock: stoppage time counts as the end of its
    period. StatsBomb's clock restarts at 45:00 for the second half even after first-half
    stoppage, so raw clock differences would count stoppage time twice."""
    start, end = PERIOD_CLOCK.get(period or _period_of(clock), PERIOD_CLOCK[4])
    return min(max(clock, start), end)


def minutes_played(spells: Sequence[Spell], last_period: int) -> int | None:
    """Minutes on the pitch, the way official statistics count them: a full match is 90
    (120 with extra time), whatever the stoppage time. A spell with no end lasts to the
    final whistle. Anyone who came on gets at least 1 minute; null = did not play."""
    if not spells:
        return None
    full_time = PERIOD_CLOCK[min(max(last_period, 2), 4)][1]
    intervals = []
    for start, start_period, end, end_period in spells:
        begin = _nominal(_clock(start) if start else 0, start_period)
        finish = _nominal(_clock(end), end_period) if end else full_time
        if finish > begin:
            intervals.append((begin, min(finish, full_time)))
    # Count the union of the intervals, so overlapping spells are never counted twice
    # (StatsBomb sometimes stamps shoot-out substitutions with first-half clock times).
    total, reached = 0, 0
    for begin, finish in sorted(intervals):
        begin = max(begin, reached)
        if finish > begin:
            total += finish - begin
            reached = finish
    return max(1, round(total / 60))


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


def _formations(events: list[Event]) -> dict[int, str]:
    """StatsBomb team id -> starting formation ("433"), from the Starting XI events."""
    out: dict[int, str] = {}
    for e in events:
        if e.type.name == "Starting XI":
            tactics = e.details.get("tactics")
            if isinstance(tactics, dict) and tactics.get("formation") is not None:
                out[e.team.id] = str(tactics["formation"])
    return out


def load_match(
    db: Session,
    r: Resolver,
    cs: CompetitionSeason,
    match: Match,
    lineups: list[TeamLineup],
    events: list[Event],
    frames: list[Frame360] | None = None,
    *,
    force: bool = False,
) -> Result:
    existing = db.scalars(
        select(FootballMatch).where(
            FootballMatch.data_source_id == r.source.id,
            FootballMatch.external_id == str(match.match_id),
        )
    ).one_or_none()
    has_360 = bool(frames)
    if (
        existing is not None
        and existing.source_updated == match.last_updated
        and existing.has_360 == has_360
        and not force
    ):
        return "unchanged"
    check_score(match, events)  # raises before anything is written

    gender = match.home_team.gender or cs.competition_gender
    # StatsBomb team id -> our team id. Names come from the match list (see goals_from_events).
    team_ids = {
        t.id: r.team(t.name, gender, t.country.name if t.country else None)
        for t in (match.home_team, match.away_team)
    }
    for lineup in lineups:
        if lineup.team_id not in team_ids:
            raise ValueError(f"lineup for unknown team {lineup.team_name!r} ({lineup.team_id})")

    result: Result = "inserted"
    if existing is not None:
        db.execute(delete(FootballMatch).where(FootballMatch.id == existing.id))
        db.flush()
        result = "updated"

    _, shootout = goals_from_events(events)
    had_shootout = any(e.period == SHOOTOUT for e in events)
    formations = _formations(events)
    stadium, referee, meta = match.stadium, match.referee, match.metadata
    fm = FootballMatch(
        data_source_id=r.source.id,
        external_id=str(match.match_id),
        source_updated=match.last_updated,
        season_id=r.season(cs),
        match_date=match.match_date,
        kick_off=match.kick_off,
        stage=match.competition_stage.name if match.competition_stage else None,
        match_week=match.match_week,
        home_team_id=team_ids[match.home_team.id],
        away_team_id=team_ids[match.away_team.id],
        home_score=match.home_score,
        away_score=match.away_score,
        home_penalties=shootout[match.home_team.id] if had_shootout else None,
        away_penalties=shootout[match.away_team.id] if had_shootout else None,
        venue_id=r.venue(
            stadium.id, stadium.name, stadium.country.name if stadium.country else None
        )
        if stadium
        else None,
        referee=referee.name if referee else None,
        referee_country=referee.country.name if referee and referee.country else None,
        data_version=meta.data_version if meta else None,
        shot_fidelity_version=meta.shot_fidelity_version if meta else None,
        xy_fidelity_version=meta.xy_fidelity_version if meta else None,
        group_name=match.home_team.group or match.away_team.group,
        home_formation=formations.get(match.home_team.id),
        away_formation=formations.get(match.away_team.id),
        has_360=has_360,
    )
    db.add(fm)
    db.flush()

    regular = [e for e in events if e.period != SHOOTOUT]
    last_period = max((e.period for e in regular), default=2)
    lineup_rows = []
    for lineup in lineups:
        for p in lineup.lineup:
            spells = [(s.from_, s.from_period, s.to, s.to_period) for s in p.positions]
            lineup_rows.append(
                {
                    "match_id": fm.id,
                    "person_id": r.person(
                        p.player_id,
                        p.display_name,
                        full_name=p.player_name,
                        country=p.country.name if p.country else None,
                    ),
                    "team_id": team_ids[lineup.team_id],
                    "jersey_number": p.jersey_number,
                    "started": bool(p.positions) and p.positions[0].start_reason == "Starting XI",
                    "position": p.positions[0].position if p.positions else None,
                    "minutes": minutes_played(spells, last_period),
                }
            )
    if lineup_rows:
        db.execute(insert(FootballLineupPlayer), lineup_rows)

    spell_rows: list[dict[str, Any]] = []
    card_rows: list[dict[str, Any]] = []
    for lineup in lineups:
        for p in lineup.lineup:
            pid = r.person(p.player_id, p.display_name)
            for seq, sp in enumerate(p.positions, start=1):
                spell_rows.append(
                    {
                        "match_id": fm.id,
                        "person_id": pid,
                        "seq": seq,
                        "position": sp.position,
                        "from_clock": sp.from_,
                        "to_clock": sp.to,
                        "from_period": sp.from_period,
                        "to_period": sp.to_period,
                        "start_reason": sp.start_reason,
                        "end_reason": sp.end_reason,
                    }
                )
            for seq, c in enumerate(p.cards, start=1):
                card_rows.append(
                    {
                        "match_id": fm.id,
                        "person_id": pid,
                        "seq": seq,
                        "team_id": team_ids[lineup.team_id],
                        "card_type": c.card_type,
                        "reason": c.reason,
                        "period": c.period,
                        "clock": card_clock(c, p.player_id, events),
                    }
                )
    if spell_rows:
        db.execute(insert(FootballPositionSpell), spell_rows)
    if card_rows:
        db.execute(insert(FootballCard), card_rows)
    manager_rows = {
        (fm.id, r.manager(m)): team_ids[t.id]
        for t in (match.home_team, match.away_team)
        for m in t.managers
    }
    if manager_rows:
        db.execute(
            insert(FootballMatchManager),
            [{"match_id": m, "person_id": p, "team_id": t} for (m, p), t in manager_rows.items()],
        )

    event_rows: list[dict[str, Any]] = []
    shot_rows: list[dict[str, Any]] = []
    pass_rows: list[dict[str, Any]] = []
    for e in events:
        team_id = team_ids.get(e.team.id)
        possession_team_id = team_ids.get(e.possession_team.id)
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
                "details": e.details or None,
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
    if frames:
        idx_of = {e.id: e.index for e in events}
        frame_rows = [
            {
                "match_id": fm.id,
                "idx": idx_of[f.event_uuid],
                "visible_area": [round(v, 2) for v in f.visible_area],
                "players": [
                    [
                        round(p.location[0], 2),
                        round(p.location[1], 2),
                        p.teammate + 2 * p.actor + 4 * p.keeper,
                    ]
                    for p in f.freeze_frame
                ],
            }
            for f in frames
            if f.event_uuid in idx_of  # frames for events the source no longer lists
        ]
        if frame_rows:
            db.execute(insert(FootballFrame360), frame_rows)

    lines = player_match_lines(lineups, events)
    player_rows = []
    for lineup in lineups:
        for p in lineup.lineup:
            spells = [(s.from_, s.from_period, s.to, s.to_period) for s in p.positions]
            player_rows.append(
                {
                    "match_id": fm.id,
                    "person_id": r.person(p.player_id, p.display_name),
                    "team_id": team_ids[lineup.team_id],
                    "started": bool(p.positions) and p.positions[0].start_reason == "Starting XI",
                    "minutes": minutes_played(spells, last_period),
                    **lines.get(p.player_id, PlayerLine()).as_dict(),
                }
            )
    if player_rows:
        db.execute(insert(FootballPlayerMatch), player_rows)
    return result
