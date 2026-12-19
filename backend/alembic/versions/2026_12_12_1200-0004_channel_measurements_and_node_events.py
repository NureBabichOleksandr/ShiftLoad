"""channel measurements and node events

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NODE_EVENT_KINDS = (
    "boot",
    "schedule_applied",
    "schedule_rejected",
    "schedule_expired",
    "switch_verified",
    "switch_failed",
    "limit_tripped",
    "limit_cleared",
    "config_changed",
)


def upgrade() -> None:
    """Per-channel readings (hypertable) and the node event log."""
    op.create_table(
        "channel_measurements",
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("channel_no", sa.SmallInteger(), nullable=False),
        sa.Column("voltage_v", sa.REAL(), nullable=False),
        sa.Column("current_a", sa.REAL(), nullable=False),
        sa.Column("is_on", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "channel_no >= 0", name=op.f("ck_channel_measurements_channel_non_negative")
        ),
        sa.CheckConstraint(
            "voltage_v >= 0", name=op.f("ck_channel_measurements_voltage_non_negative")
        ),
        sa.CheckConstraint(
            "current_a >= 0", name=op.f("ck_channel_measurements_current_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.node_id"],
            name=op.f("fk_channel_measurements_node_id_nodes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "node_id", "measured_at", "channel_no", name=op.f("pk_channel_measurements")
        ),
    )
    # partition by time; the PK already contains the partitioning column
    op.execute(
        "SELECT create_hypertable('channel_measurements', 'measured_at', "
        "chunk_time_interval => INTERVAL '1 day', create_default_indexes => FALSE)"
    )

    op.create_table(
        "node_events",
        sa.Column(
            "event_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                *NODE_EVENT_KINDS,
                name="kind",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("channel_no", sa.SmallInteger(), server_default="-1", nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.node_id"],
            name=op.f("fk_node_events_node_id_nodes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_node_events")),
    )
    op.create_index(
        "uq_node_events_identity",
        "node_events",
        ["node_id", "occurred_at", "kind", "channel_no"],
        unique=True,
    )
    op.create_index(
        "ix_node_events_node_time",
        "node_events",
        ["node_id", sa.literal_column("occurred_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    """Drop the node event log and the per-channel readings."""
    op.drop_index("ix_node_events_node_time", table_name="node_events")
    op.drop_index("uq_node_events_identity", table_name="node_events")
    op.drop_table("node_events")
    op.drop_table("channel_measurements")
