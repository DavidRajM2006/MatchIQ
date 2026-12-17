"""Derive batting and bowling scorecards from ball-by-ball rows.

Pure functions, no database access, so the cricket rules are easy to unit-test.
Conventions used (standard scorecard practice):
- Balls faced: every delivery to the batter except wides (no-balls DO count as faced).
- Fours / sixes: 4 or 6 off the bat that reached the boundary (not `non_boundary`).
- Bowler's legal balls: deliveries that are neither wides nor no-balls.
- Runs conceded by bowler: runs off the bat + wides + no-balls (byes, leg-byes and
  penalty runs are not charged to the bowler).
- Bowler's wickets: bowled, caught, c&b, lbw, stumped, hit wicket (not run outs etc.).
- Maiden: a complete over bowled entirely by one bowler conceding no runs.
- Team wickets exclude "retired hurt" / "retired not out".
- Partnership: consecutive deliveries with the same two batters at the crease. Its runs
  include extras; its balls exclude wides (as for balls faced). It ends when either
  batter leaves (a wicket or a retirement).
- Fall of wickets: team score and overs (legal balls) at each team wicket.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from app.cricket.models import BOWLER_WICKET_KINDS, NOT_A_TEAM_WICKET


@dataclass(frozen=True)
class WicketRow:
    player_out: str
    kind: str
    fielders: tuple[str, ...] = ()


@dataclass(frozen=True)
class DeliveryRow:
    over_number: int
    batter: str
    non_striker: str
    bowler: str
    runs_batter: int
    runs_total: int
    non_boundary: bool = False
    wides: int = 0
    noballs: int = 0
    byes: int = 0
    legbyes: int = 0
    penalty: int = 0
    wickets: tuple[WicketRow, ...] = ()


@dataclass
class BattingLine:
    name: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    dismissal: str = "not out"
    dismissal_kind: str | None = None
    bowler: str | None = None
    fielders: list[str] = field(default_factory=list)

    @property
    def strike_rate(self) -> float | None:
        return round(self.runs * 100 / self.balls, 2) if self.balls else None


@dataclass
class BowlingLine:
    name: str
    legal_balls: int = 0
    maidens: int = 0
    runs: int = 0
    wickets: int = 0
    wides: int = 0
    noballs: int = 0

    def overs(self, balls_per_over: int) -> str:
        return f"{self.legal_balls // balls_per_over}.{self.legal_balls % balls_per_over}"

    def economy(self, balls_per_over: int) -> float | None:
        if not self.legal_balls:
            return None
        return round(self.runs * balls_per_over / self.legal_balls, 2)


@dataclass
class Extras:
    byes: int = 0
    legbyes: int = 0
    wides: int = 0
    noballs: int = 0
    penalty: int = 0

    @property
    def total(self) -> int:
        return self.byes + self.legbyes + self.wides + self.noballs + self.penalty


@dataclass
class Partnership:
    wicket: int  # the wicket this partnership was for (1 = opening stand)
    batter1: str  # the batter who arrived first
    batter2: str
    runs: int = 0
    balls: int = 0
    batter1_runs: int = 0
    batter2_runs: int = 0
    ended_by_wicket: bool = False
    ended: bool = False


@dataclass(frozen=True)
class FallOfWicket:
    wicket: int
    score: int
    player_out: str
    legal_balls: int  # balls bowled in the innings when the wicket fell


@dataclass
class InningsCard:
    total: int
    wickets: int
    legal_balls: int
    extras: Extras
    batting: list[BattingLine]
    bowling: list[BowlingLine]
    did_not_bat: list[str]
    partnerships: list[Partnership] = field(default_factory=list)
    fall_of_wickets: list[FallOfWicket] = field(default_factory=list)

    def overs(self, balls_per_over: int) -> str:
        return f"{self.legal_balls // balls_per_over}.{self.legal_balls % balls_per_over}"


def _describe(kind: str, bowler: str, fielders: tuple[str, ...]) -> str:
    f = fielders[0] if fielders else None
    match kind:
        case "bowled":
            return f"b {bowler}"
        case "lbw":
            return f"lbw b {bowler}"
        case "caught and bowled":
            return f"c & b {bowler}"
        case "caught":
            return f"c {f} b {bowler}" if f else f"c ? b {bowler}"
        case "stumped":
            return f"st {f} b {bowler}" if f else f"st ? b {bowler}"
        case "hit wicket":
            return f"hit wicket b {bowler}"
        case "run out":
            return f"run out ({'/'.join(fielders)})" if fielders else "run out"
        case _:
            return kind


def build_innings_card(
    deliveries: list[DeliveryRow], batting_xi: list[str], balls_per_over: int
) -> InningsCard:
    batting: dict[str, BattingLine] = {}
    bowling: dict[str, BowlingLine] = {}
    extras = Extras()
    total = wickets = legal = 0
    overs: dict[int, list[DeliveryRow]] = defaultdict(list)
    partnerships: list[Partnership] = []
    fall: list[FallOfWicket] = []

    def bat(name: str) -> BattingLine:
        # dict preserves insertion order = order batters came to the crease
        return batting.setdefault(name, BattingLine(name))

    for d in deliveries:
        for name in (d.batter, d.non_striker):
            line = bat(name)
            if line.dismissal_kind in NOT_A_TEAM_WICKET:  # retired hurt, came back later
                line.dismissal, line.dismissal_kind = "not out", None
        overs[d.over_number].append(d)
        order = list(batting)
        pair = sorted((d.batter, d.non_striker), key=order.index)
        current = partnerships[-1] if partnerships else None
        if current is None or current.ended or [current.batter1, current.batter2] != pair:
            if current is not None:
                current.ended = True  # a batter changed without a recorded wicket
            current = Partnership(wicket=wickets + 1, batter1=pair[0], batter2=pair[1])
            partnerships.append(current)
        current.runs += d.runs_total
        current.balls += not d.wides
        if d.batter == current.batter1:
            current.batter1_runs += d.runs_batter
        else:
            current.batter2_runs += d.runs_batter
        total += d.runs_total
        extras.byes += d.byes
        extras.legbyes += d.legbyes
        extras.wides += d.wides
        extras.noballs += d.noballs
        extras.penalty += d.penalty

        b = batting[d.batter]
        b.runs += d.runs_batter
        if not d.wides:
            b.balls += 1
        if not d.non_boundary:
            b.fours += d.runs_batter == 4
            b.sixes += d.runs_batter == 6

        bw = bowling.setdefault(d.bowler, BowlingLine(d.bowler))
        is_legal = not d.wides and not d.noballs
        legal += is_legal
        bw.legal_balls += is_legal
        bw.runs += d.runs_batter + d.wides + d.noballs
        bw.wides += d.wides
        bw.noballs += d.noballs

        for w in d.wickets:
            out = bat(w.player_out)
            out.dismissal_kind = w.kind
            out.dismissal = _describe(w.kind, d.bowler, w.fielders)
            out.fielders = list(w.fielders)
            if w.kind in BOWLER_WICKET_KINDS:
                out.bowler = d.bowler
                bw.wickets += 1
            current.ended = True
            if w.kind not in NOT_A_TEAM_WICKET:
                wickets += 1
                current.ended_by_wicket = True
                fall.append(FallOfWicket(wickets, total, w.player_out, legal))

    for balls in overs.values():
        bowlers = {d.bowler for d in balls}
        legal_in_over = sum(1 for d in balls if not d.wides and not d.noballs)
        conceded = sum(d.runs_batter + d.wides + d.noballs for d in balls)
        if len(bowlers) == 1 and legal_in_over == balls_per_over and conceded == 0:
            bowling[balls[0].bowler].maidens += 1

    did_not_bat = [p for p in batting_xi if p not in batting]
    return InningsCard(
        total=total,
        wickets=wickets,
        legal_balls=legal,
        extras=extras,
        batting=list(batting.values()),
        bowling=list(bowling.values()),
        did_not_bat=did_not_bat,
        partnerships=partnerships,
        fall_of_wickets=fall,
    )
