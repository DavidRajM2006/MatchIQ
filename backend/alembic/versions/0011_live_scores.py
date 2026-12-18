"""live scores: saved provider pages, request allowance and the data source

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-18 11:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

data_source = sa.table(
    "data_source",
    *(sa.column(c) for c in ("slug", "name", "kind", "url", "licence", "attribution")),
)


def upgrade() -> None:
    op.create_table(
        "live_page",
        sa.Column("sport", sa.String(length=20), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("page_offset", sa.Integer(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column(
            "matches",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("sport", "day", "page_offset", name=op.f("pk_live_page")),
    )
    op.create_table(
        "live_quota",
        sa.Column("sport", sa.String(length=20), nullable=False),
        sa.Column("daily_limit", sa.Integer(), nullable=False),
        sa.Column("remaining", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("problem", sa.String(length=200), nullable=True),
        sa.PrimaryKeyConstraint("sport", name=op.f("pk_live_quota")),
    )
    op.bulk_insert(
        data_source,
        [
            {
                "slug": "highlightly",
                "name": "Highlightly",
                "kind": "live",
                "url": "https://highlightly.net",
                "licence": "Highlightly Terms & Conditions (free Basic plan)",
                "attribution": "Live scores from Highlightly (highlightly.net). "
                "Scores can be delayed or corrected.",
            }
        ],
    )


def downgrade() -> None:
    op.execute("DELETE FROM data_source WHERE slug = 'highlightly'")
    op.drop_table("live_quota")
    op.drop_table("live_page")
