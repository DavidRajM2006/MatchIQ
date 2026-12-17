"""Per-player match statistics, worked out from one match's events and lineups.

The importer stores one row per player per match (fb_player_match); every player page,
leaderboard and comparison reads those rows, so figures always agree across pages.

Definitions (docs/football-statistics.md):
- Penalty shoot-outs (period 5) never count, except for cards.
- Goals: shots with outcome Goal, penalties included. Own goals are listed separately
  and are not the player's goals.
- Shots on target: Goal, Saved, Saved to Post.
- xG: StatsBomb's expected-goals value, summed. npxG leaves out penalties.
- Assists: passes StatsBomb marks as goal assists. Key passes: passes leading to a shot
  (shot assists and goal assists).
- Passes completed: passes with no outcome (StatsBomb records only failed outcomes).
- Dribbles: take-ons; completed when the outcome is Complete.
- Tackles: duels of type Tackle; won when the outcome is Won or a Success variant.
- Interceptions: Interception events.
- Cards from the lineups: a second yellow counts as a yellow and a red.
- Defending: pressures, ball recoveries (not failed ones), clearances, blocks: events of
  those types. Aerials won: any event StatsBomb marks aerial_won.
- Fouls committed / won, dispossessed, carries, through balls: events of those types.
- Goalkeepers: saves are Goal Keeper events whose type is a save ("Shot Saved",
  "Penalty Saved", "Save", ...); goals conceded are "Goal Conceded" / "Penalty Conceded".
"""

from collections import defaultdict
from dataclasses import dataclass, fields

from app.football.ingest.schema import Event, TeamLineup

SHOOTOUT = 5
ON_TARGET = frozenset({"Goal", "Saved", "Saved to Post"})
TACKLE_WON = frozenset({"Won", "Success", "Success In Play", "Success Out"})
GK_SAVES = frozenset(
    {
        "Shot Saved",
        "Shot Saved to Post",
        "Shot Saved Off Target",
        "Penalty Saved",
        "Penalty Saved to Post",
        "Save",
    }
)
GK_CONCEDED = frozenset({"Goal Conceded", "Penalty Conceded"})
SIMPLE_COUNTS = {
    "Pressure": "pressures",
    "Clearance": "clearances",
    "Block": "blocks",
    "Foul Committed": "fouls_committed",
    "Foul Won": "fouls_won",
    "Dispossessed": "dispossessed",
    "Carry": "carries",
}


@dataclass
class PlayerLine:
    goals: int = 0
    penalty_goals: int = 0
    own_goals: int = 0
    shots: int = 0
    shots_on_target: int = 0
    xg: float = 0.0
    npxg: float = 0.0
    assists: int = 0
    key_passes: int = 0
    passes: int = 0
    passes_completed: int = 0
    crosses: int = 0
    dribbles: int = 0
    dribbles_completed: int = 0
    tackles: int = 0
    tackles_won: int = 0
    interceptions: int = 0
    yellow_cards: int = 0
    red_cards: int = 0
    through_balls: int = 0
    carries: int = 0
    pressures: int = 0
    ball_recoveries: int = 0
    clearances: int = 0
    blocks: int = 0
    aerials_won: int = 0
    fouls_committed: int = 0
    fouls_won: int = 0
    dispossessed: int = 0
    saves: int = 0
    goals_conceded: int = 0

    def as_dict(self) -> dict[str, float]:
        return {f.name: getattr(self, f.name) for f in fields(self)}


def _outcome(e: Event, key: str) -> str | None:
    detail = e.details.get(key)
    if isinstance(detail, dict):
        outcome = detail.get("outcome")
        if isinstance(outcome, dict) and isinstance(outcome.get("name"), str):
            return str(outcome["name"])
    return None


def _flag(e: Event, key: str, flag: str) -> bool:
    detail = e.details.get(key)
    return isinstance(detail, dict) and detail.get(flag) is True


def _named(e: Event, key: str, field: str) -> str | None:
    detail = e.details.get(key)
    if isinstance(detail, dict) and isinstance(detail.get(field), dict):
        name = detail[field].get("name")
        return str(name) if isinstance(name, str) else None
    return None


def _duel_type(e: Event) -> str | None:
    duel = e.details.get("duel")
    if isinstance(duel, dict) and isinstance(duel.get("type"), dict):
        name = duel["type"].get("name")
        return str(name) if isinstance(name, str) else None
    return None


def player_match_lines(lineups: list[TeamLineup], events: list[Event]) -> dict[int, PlayerLine]:
    """StatsBomb player id -> that player's statistics in the match."""
    lines: dict[int, PlayerLine] = defaultdict(PlayerLine)
    for lineup in lineups:
        for p in lineup.lineup:
            line = lines[p.player_id]
            for card in p.cards:
                if card.card_type in ("Yellow Card", "Second Yellow"):
                    line.yellow_cards += 1
                if card.card_type in ("Red Card", "Second Yellow"):
                    line.red_cards += 1

    for e in events:
        if e.period == SHOOTOUT or e.player is None:
            continue
        line = lines[e.player.id]
        kind = e.type.name
        if any(isinstance(d, dict) and d.get("aerial_won") is True for d in e.details.values()):
            line.aerials_won += 1
        if kind in SIMPLE_COUNTS:
            field = SIMPLE_COUNTS[kind]
            setattr(line, field, getattr(line, field) + 1)
        if e.shot is not None:
            penalty = e.shot.type is not None and e.shot.type.name == "Penalty"
            line.shots += 1
            line.xg += e.shot.statsbomb_xg
            if not penalty:
                line.npxg += e.shot.statsbomb_xg
            if e.shot.outcome.name in ON_TARGET:
                line.shots_on_target += 1
            if e.shot.outcome.name == "Goal":
                line.goals += 1
                line.penalty_goals += penalty
        elif e.pass_ is not None:
            line.passes += 1
            line.passes_completed += e.pass_.outcome is None
            line.crosses += e.pass_.cross
            line.assists += e.pass_.goal_assist
            line.key_passes += e.pass_.goal_assist or e.pass_.shot_assist
            line.through_balls += _flag(e, "pass", "through_ball")
        elif kind == "Own Goal Against":
            line.own_goals += 1
        elif kind == "Dribble":
            line.dribbles += 1
            line.dribbles_completed += _outcome(e, "dribble") == "Complete"
        elif kind == "Duel" and _duel_type(e) == "Tackle":
            line.tackles += 1
            line.tackles_won += _outcome(e, "duel") in TACKLE_WON
        elif kind == "Interception":
            line.interceptions += 1
        elif kind == "Ball Recovery":
            line.ball_recoveries += not _flag(e, "ball_recovery", "recovery_failure")
        elif kind == "Goal Keeper":
            gk = _named(e, "goalkeeper", "type")
            line.saves += gk in GK_SAVES
            line.goals_conceded += gk in GK_CONCEDED
    for line in lines.values():
        line.xg = round(line.xg, 4)
        line.npxg = round(line.npxg, 4)
    return dict(lines)
