"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-05 11:49:14.063006

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create all tables; measurements becomes a TimescaleDB hypertable."""
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
    op.create_table(
        "sites",
        sa.Column(
            "site_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("timezone", sa.String(length=64), server_default="Europe/Kyiv", nullable=False),
        sa.Column(
            "strategy",
            sa.Enum(
                "self_consumption",
                "tariff",
                name="strategy",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("pv_peak_power_w", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "auto_accept_plans", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("pv_peak_power_w > 0", name=op.f("ck_sites_pv_peak_power_positive")),
        sa.PrimaryKeyConstraint("site_id", name=op.f("pk_sites")),
    )
    op.create_table(
        "users",
        sa.Column(
            "user_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "forecasts",
        sa.Column(
            "forecast_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column(
            "source",
            sa.Enum(
                "weather_api",
                "historical",
                "scenario",
                name="source",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("horizon_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["sites.site_id"],
            name=op.f("fk_forecasts_site_id_sites"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("forecast_id", name=op.f("pk_forecasts")),
    )
    op.create_index(
        "ix_forecasts_site_created",
        "forecasts",
        ["site_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "nodes",
        sa.Column(
            "node_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("site_id", sa.Uuid(), nullable=True),
        sa.Column("serial_number", sa.String(length=64), nullable=False),
        sa.Column("api_key_hash", sa.String(length=128), nullable=False),
        sa.Column("firmware_version", sa.String(length=32), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "registered",
                "online",
                "offline",
                "decommissioned",
                name="status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="registered",
            nullable=False,
        ),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_limit_ma", sa.Integer(), nullable=False),
        sa.CheckConstraint("current_limit_ma > 0", name=op.f("ck_nodes_current_limit_positive")),
        sa.ForeignKeyConstraint(
            ["site_id"], ["sites.site_id"], name=op.f("fk_nodes_site_id_sites"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("node_id", name=op.f("pk_nodes")),
        sa.UniqueConstraint("api_key_hash", name=op.f("uq_nodes_api_key_hash")),
        sa.UniqueConstraint("serial_number", name=op.f("uq_nodes_serial_number")),
    )
    op.create_index(op.f("ix_nodes_site_id"), "nodes", ["site_id"], unique=False)
    op.create_table(
        "notifications",
        sa.Column(
            "notification_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "fault",
                "limit_violation",
                "schedule_rejected",
                "connection_lost",
                "plan_ready",
                name="type",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_notifications_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("notification_id", name=op.f("pk_notifications")),
    )
    op.create_index(
        "ix_notifications_user_read_created",
        "notifications",
        ["user_id", "is_read", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "storages",
        sa.Column(
            "storage_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("capacity_wh", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("reserve_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("max_power_w", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.CheckConstraint("capacity_wh > 0", name=op.f("ck_storages_capacity_positive")),
        sa.CheckConstraint("max_power_w > 0", name=op.f("ck_storages_max_power_positive")),
        sa.CheckConstraint("reserve_pct BETWEEN 0 AND 100", name=op.f("ck_storages_reserve_range")),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["sites.site_id"],
            name=op.f("fk_storages_site_id_sites"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("storage_id", name=op.f("pk_storages")),
    )
    op.create_index(op.f("ix_storages_site_id"), "storages", ["site_id"], unique=False)
    op.create_table(
        "tariffs",
        sa.Column(
            "tariff_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("price_per_kwh", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="UAH", nullable=False),
        sa.CheckConstraint("end_time <> start_time", name=op.f("ck_tariffs_zone")),
        sa.CheckConstraint("price_per_kwh >= 0", name=op.f("ck_tariffs_price_non_negative")),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["sites.site_id"],
            name=op.f("fk_tariffs_site_id_sites"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("tariff_id", name=op.f("pk_tariffs")),
        sa.UniqueConstraint("site_id", "start_time", name="uq_tariffs_site_start"),
    )
    op.create_table(
        "user_site",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "owner",
                "technician",
                name="role",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["sites.site_id"],
            name=op.f("fk_user_site_site_id_sites"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_user_site_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "site_id", name=op.f("pk_user_site")),
    )
    op.create_index(op.f("ix_user_site_site_id"), "user_site", ["site_id"], unique=False)
    op.create_table(
        "devices",
        sa.Column(
            "device_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=True),
        sa.Column("channel_no", sa.SmallInteger(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("declared_power_w", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("priority", sa.SmallInteger(), nullable=False),
        sa.Column("window_start", sa.Time(), nullable=True),
        sa.Column("window_end", sa.Time(), nullable=True),
        sa.Column(
            "safe_state",
            sa.Enum("on", "off", name="safe_state", native_enum=False, create_constraint=True),
            server_default="off",
            nullable=False,
        ),
        sa.CheckConstraint(
            "(node_id IS NULL) = (channel_no IS NULL)", name=op.f("ck_devices_channel")
        ),
        sa.CheckConstraint(
            "(window_start IS NULL) = (window_end IS NULL)", name=op.f("ck_devices_window")
        ),
        sa.CheckConstraint("channel_no >= 0", name=op.f("ck_devices_channel_non_negative")),
        sa.CheckConstraint("declared_power_w > 0", name=op.f("ck_devices_power_positive")),
        sa.CheckConstraint("priority BETWEEN 1 AND 5", name=op.f("ck_devices_priority_range")),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.node_id"],
            name=op.f("fk_devices_node_id_nodes"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["site_id"],
            ["sites.site_id"],
            name=op.f("fk_devices_site_id_sites"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("device_id", name=op.f("pk_devices")),
        sa.UniqueConstraint("node_id", "channel_no", name="uq_devices_node_channel"),
    )
    op.create_index(op.f("ix_devices_site_id"), "devices", ["site_id"], unique=False)
    op.create_table(
        "forecast_hours",
        sa.Column(
            "forecast_hours_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("forecast_id", sa.Uuid(), nullable=False),
        sa.Column("demand_wh", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("generation_wh", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("hour_start", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("demand_wh >= 0", name=op.f("ck_forecast_hours_demand_non_negative")),
        sa.CheckConstraint(
            "generation_wh >= 0", name=op.f("ck_forecast_hours_generation_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["forecast_id"],
            ["forecasts.forecast_id"],
            name=op.f("fk_forecast_hours_forecast_id_forecasts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("forecast_hours_id", name=op.f("pk_forecast_hours")),
        sa.UniqueConstraint("forecast_id", "hour_start", name="uq_forecast_hours_hour"),
    )
    op.create_table(
        "measurements",
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voltage_v", sa.REAL(), nullable=False),
        sa.Column("current_a", sa.REAL(), nullable=False),
        sa.Column("illuminance_lux", sa.REAL(), nullable=True),
        sa.Column("storage_soc_pct", sa.REAL(), nullable=True),
        sa.CheckConstraint("current_a >= 0", name=op.f("ck_measurements_current_non_negative")),
        sa.CheckConstraint(
            "illuminance_lux >= 0", name=op.f("ck_measurements_illuminance_non_negative")
        ),
        sa.CheckConstraint(
            "storage_soc_pct BETWEEN 0 AND 100", name=op.f("ck_measurements_soc_range")
        ),
        sa.CheckConstraint("voltage_v >= 0", name=op.f("ck_measurements_voltage_non_negative")),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.node_id"],
            name=op.f("fk_measurements_node_id_nodes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("node_id", "measured_at", name=op.f("pk_measurements")),
    )
    # partition by time; the PK (node_id, measured_at) already contains the partitioning column
    op.execute(
        "SELECT create_hypertable('measurements', 'measured_at', "
        "chunk_time_interval => INTERVAL '1 day', create_default_indexes => FALSE)"
    )
    op.create_table(
        "plans",
        sa.Column(
            "plan_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("forecast_id", sa.Uuid(), nullable=False),
        sa.Column(
            "strategy",
            sa.Enum(
                "baseline",
                "self_consumption",
                "tariff",
                name="strategy",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "proposed",
                "accepted",
                "rejected",
                "expired",
                name="status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="proposed",
            nullable=False,
        ),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("self_consumption_wh", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("grid_import_wh", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("cost", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status <> 'accepted' OR accepted_at IS NOT NULL", name=op.f("ck_plans_accepted")
        ),
        sa.CheckConstraint("grid_import_wh >= 0", name=op.f("ck_plans_grid_import_non_negative")),
        sa.CheckConstraint(
            "self_consumption_wh >= 0", name=op.f("ck_plans_self_consumption_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["forecast_id"],
            ["forecasts.forecast_id"],
            name=op.f("fk_plans_forecast_id_forecasts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("plan_id", name=op.f("pk_plans")),
        sa.UniqueConstraint("forecast_id", "strategy", name="uq_plans_forecast_strategy"),
    )
    op.create_table(
        "explanations",
        sa.Column(
            "explanation_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=2), server_default="uk", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.plan_id"],
            name=op.f("fk_explanations_plan_id_plans"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("explanation_id", name=op.f("pk_explanations")),
    )
    op.create_index(op.f("ix_explanations_plan_id"), "explanations", ["plan_id"], unique=False)
    op.create_table(
        "plan_slots",
        sa.Column(
            "slot_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("device_id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "state",
            sa.Enum("on", "off", name="state", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Enum(
                "surplus",
                "cheap_tariff",
                "window_required",
                "priority",
                name="reason",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.CheckConstraint("end_at > start_at", name=op.f("ck_plan_slots_interval")),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.device_id"],
            name=op.f("fk_plan_slots_device_id_devices"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.plan_id"],
            name=op.f("fk_plan_slots_plan_id_plans"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("slot_id", name=op.f("pk_plan_slots")),
    )
    op.create_index(
        "ix_plan_slots_device_start", "plan_slots", ["device_id", "start_at"], unique=False
    )
    op.create_index(op.f("ix_plan_slots_plan_id"), "plan_slots", ["plan_id"], unique=False)


def downgrade() -> None:
    """Drop everything in reverse dependency order."""
    op.drop_index(op.f("ix_plan_slots_plan_id"), table_name="plan_slots")
    op.drop_index("ix_plan_slots_device_start", table_name="plan_slots")
    op.drop_table("plan_slots")
    op.drop_index(op.f("ix_explanations_plan_id"), table_name="explanations")
    op.drop_table("explanations")
    op.drop_table("plans")
    op.drop_table("measurements")
    op.drop_table("forecast_hours")
    op.drop_index(op.f("ix_devices_site_id"), table_name="devices")
    op.drop_table("devices")
    op.drop_index(op.f("ix_user_site_site_id"), table_name="user_site")
    op.drop_table("user_site")
    op.drop_table("tariffs")
    op.drop_index(op.f("ix_storages_site_id"), table_name="storages")
    op.drop_table("storages")
    op.drop_index("ix_notifications_user_read_created", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index(op.f("ix_nodes_site_id"), table_name="nodes")
    op.drop_table("nodes")
    op.drop_index("ix_forecasts_site_created", table_name="forecasts")
    op.drop_table("forecasts")
    op.drop_table("users")
    op.drop_table("sites")
    # the timescaledb extension is left installed: it may be used by other schemas
