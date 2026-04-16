"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-16
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "papers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("paper_id", sa.String(64), nullable=False),
        sa.Column("title", sa.Text),
        sa.Column("authors", sa.Text),
        sa.Column("abstract_raw", sa.Text),
        sa.Column("abstract_sanitized", sa.Text),
        sa.Column("upvotes", sa.Integer, default=0),
        sa.Column("upvote_score", sa.Float, default=0.0),
        sa.Column("novelty_score", sa.Float, default=0.0),
        sa.Column("lifecycle_phase", sa.String(64), nullable=True),
        sa.Column("published_at", sa.Date, nullable=False),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("fetched_at", sa.DateTime),
        sa.UniqueConstraint("paper_id", name="uq_paper_arxiv_id"),
    )

    op.create_table(
        "fetch_jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("granularity", sa.String(16), nullable=False),
        sa.Column("date_ref", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, default="RUNNING"),
        sa.Column("paper_count", sa.Integer, default=0),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime, nullable=False),
        sa.Column("completed_at", sa.DateTime, nullable=True),
    )

    op.create_table(
        "topics",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("granularity", sa.String(16)),
        sa.Column("paper_count", sa.Integer, default=0),
        sa.Column("first_seen", sa.Date),
        sa.Column("last_seen", sa.Date),
        sa.Column("monthly_counts", sa.Text),
        sa.UniqueConstraint("label", "granularity", name="uq_topic_label_gran"),
    )

    op.create_table(
        "topic_cooccurrence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("topic_a", sa.String(255), nullable=False),
        sa.Column("topic_b", sa.String(255), nullable=False),
        sa.Column("raw_count", sa.Integer, default=0),
        sa.Column("jaccard", sa.Float, default=0.0),
        sa.Column("updated_at", sa.DateTime),
        sa.UniqueConstraint("topic_a", "topic_b", name="uq_cooc_pair"),
    )

    op.create_table(
        "topic_lifecycle",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("topic_label", sa.String(255)),
        sa.Column("bimonth", sa.String(16)),
        sa.Column("phase", sa.String(64)),
        sa.Column("peak_proportion", sa.Float),
        sa.Column("current_proportion", sa.Float),
        sa.Column("delta", sa.Float),
        sa.Column("ols_slope_6m", sa.Float),
        sa.Column("recent_fraction", sa.Float),
        sa.Column("months_active", sa.Integer),
        sa.Column("total_papers", sa.Integer),
        sa.Column("computed_at", sa.DateTime),
    )

    op.create_table(
        "index_status",
        sa.Column("paper_id", sa.String(64), primary_key=True),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("indexed_at", sa.DateTime),
        sa.Column("chunk_ids", sa.String(512)),
    )

    op.create_table(
        "agent_checkpoints",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column("node_name", sa.String(64), nullable=False),
        sa.Column("state_json", sa.Text),
        sa.Column("created_at", sa.DateTime),
    )

    op.create_table(
        "trend_reports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("query", sa.Text),
        sa.Column("granularity", sa.String(16)),
        sa.Column("date_ref", sa.String(32)),
        sa.Column("report_json", sa.Text),
        sa.Column("is_partial", sa.Boolean, default=False),
        sa.Column("agent_steps_used", sa.Integer),
        sa.Column("generated_at", sa.DateTime),
    )

    op.create_table(
        "user_memory",
        sa.Column("user_id", sa.String(128), primary_key=True),
        sa.Column("memory_json", sa.Text),
        sa.Column("updated_at", sa.DateTime),
    )

    # Indexes for common queries
    op.create_index("ix_papers_published_at", "papers", ["published_at"])
    op.create_index("ix_papers_novelty_score", "papers", ["novelty_score"])
    op.create_index("ix_topic_lifecycle_label", "topic_lifecycle", ["topic_label"])
    op.create_index("ix_agent_checkpoints_trace", "agent_checkpoints", ["trace_id"])
    op.create_index("ix_trend_reports_user", "trend_reports", ["user_id"])


def downgrade() -> None:
    op.drop_table("user_memory")
    op.drop_table("trend_reports")
    op.drop_table("agent_checkpoints")
    op.drop_table("index_status")
    op.drop_table("topic_lifecycle")
    op.drop_table("topic_cooccurrence")
    op.drop_table("topics")
    op.drop_table("fetch_jobs")
    op.drop_table("papers")
