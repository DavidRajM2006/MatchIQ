"""Unit tests for scorecard edge cases (no database)."""

from app.cricket.scorecard import DeliveryRow, WicketRow, build_innings_card


def ball(batter: str, bowler: str, over: int = 0, runs: int = 0, **kw: object) -> DeliveryRow:
    return DeliveryRow(
        over_number=over,
        batter=batter,
        non_striker="NS",
        bowler=bowler,
        runs_batter=runs,
        runs_total=runs + sum(v for k, v in kw.items() if isinstance(v, int)),
        **kw,  # type: ignore[arg-type]
    )


def test_retired_hurt_batter_who_returns_is_not_out() -> None:
    rows = [
        ball("X", "P", wickets=(WicketRow("X", "retired hurt"),)),
        ball("Y", "P"),
        ball("X", "P", runs=2),  # X comes back
    ]
    card = build_innings_card(rows, ["X", "Y", "NS"], 6)
    x = next(b for b in card.batting if b.name == "X")
    assert x.dismissal == "not out"
    assert card.wickets == 0


def test_over_shared_by_two_bowlers_is_not_a_maiden() -> None:
    rows = [ball("X", "P") for _ in range(3)] + [ball("X", "Q") for _ in range(3)]
    card = build_innings_card(rows, [], 6)
    assert all(b.maidens == 0 for b in card.bowling)


def test_over_with_a_wide_is_not_a_maiden_even_with_six_dots() -> None:
    rows = [ball("X", "P") for _ in range(6)] + [ball("X", "P", wides=1)]
    card = build_innings_card(rows, [], 6)
    assert card.bowling[0].maidens == 0
    assert card.bowling[0].overs(6) == "1.0"


def test_byes_not_charged_to_bowler_and_noball_ball_counts_as_faced() -> None:
    rows = [ball("X", "P", byes=4), ball("X", "P", runs=1, noballs=1)]
    card = build_innings_card(rows, [], 6)
    assert card.bowling[0].runs == 2
    assert card.bowling[0].legal_balls == 1
    assert card.batting[0].balls == 2
    assert card.total == 6


def test_strike_rate_and_economy_with_no_balls_are_none() -> None:
    card = build_innings_card([ball("X", "P", wides=1)], [], 6)
    assert card.batting[0].strike_rate is None
    assert card.bowling[0].economy(6) is None
