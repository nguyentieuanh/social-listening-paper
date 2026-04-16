"""add report_cache table

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-16
"""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "report_cache",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("granularity", sa.String(16), nullable=False),
        sa.Column("date_ref", sa.String(32), nullable=False),
        sa.Column("report_json", sa.Text, nullable=False),
        sa.Column("validation_score", sa.Float, default=0.0),
        sa.Column("validation_notes", sa.Text, default=""),
        sa.Column("web_evidence", sa.Text, default=""),
        sa.Column("llm_used", sa.Boolean, default=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("granularity", "date_ref", name="uq_report_cache_period"),
    )
    op.create_index("ix_report_cache_period", "report_cache", ["granularity", "date_ref"])


def downgrade() -> None:
    op.drop_index("ix_report_cache_period", table_name="report_cache")
    op.drop_table("report_cache")
