"""repair card times from the 100th minute on

StatsBomb's lineup files cut "113:27" to "11:27". Each such card has one foul by the same
player in the same period at the same second, which carries the full minute.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-18 11:50:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERIOD_START = {2: 45, 3: 90, 4: 105, 5: 105}


def upgrade() -> None:
    conn = op.get_bind()
    cards = conn.execute(
        sa.text(
            "SELECT match_id, person_id, seq, period, clock FROM fb_card "
            "WHERE period >= 2 AND clock LIKE '1_:%'"
        )
    ).all()
    for card in cards:
        tens, second = (int(part) for part in card.clock.split(":")[:2])
        if tens >= PERIOD_START.get(card.period, 0):
            continue
        minutes = conn.execute(
            sa.text(
                "SELECT DISTINCT minute FROM fb_event WHERE match_id = :m AND person_id = :p "
                "AND period = :period AND second = :second AND minute BETWEEN :low AND :high "
                "AND type IN ('Foul Committed', 'Bad Behaviour')"
            ),
            {
                "m": card.match_id,
                "p": card.person_id,
                "period": card.period,
                "second": second,
                "low": tens * 10,
                "high": tens * 10 + 9,
            },
        ).all()
        if len(minutes) == 1:
            conn.execute(
                sa.text(
                    "UPDATE fb_card SET clock = :clock "
                    "WHERE match_id = :m AND person_id = :p AND seq = :seq"
                ),
                {
                    "clock": f"{minutes[0].minute}:{second:02d}",
                    "m": card.match_id,
                    "p": card.person_id,
                    "seq": card.seq,
                },
            )


def downgrade() -> None:
    pass  # the cut-off times were wrong; nothing to restore
