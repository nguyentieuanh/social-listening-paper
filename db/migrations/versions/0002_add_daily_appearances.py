"""Add daily_paper_appearances table and fix paper upsert semantics

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-16

Changes:
- Add daily_paper_appearances: append-only log of (paper_id, date_ref, granularity, upvotes_snapshot)
- content_hash semantics change: now based on title+abstract only, NOT upvotes
  (upvotes tracked in daily_paper_appearances instead)
"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_paper_appearances",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("paper_id", sa.String(64), nullable=False),
        sa.Column("date_ref", sa.String(32), nullable=False),
        sa.Column("granularity", sa.String(16), nullable=False),
        sa.Column("upvotes_snapshot", sa.Integer, default=0),
        sa.Column("crawled_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint(
            "paper_id", "date_ref", "granularity", name="uq_daily_appearance"
        ),
    )
    op.create_index(
        "ix_daily_appearances_date_gran",
        "daily_paper_appearances",
        ["date_ref", "granularity"],
    )
    op.create_index(
        "ix_daily_appearances_paper",
        "daily_paper_appearances",
        ["paper_id"],
    )


def downgrade() -> None:
    op.drop_table("daily_paper_appearances")
