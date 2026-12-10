"""user roles and blocking

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05 15:14:54.610367

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the platform role and the blocking flag to users."""
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.Enum("user", "admin", name="role", native_enum=False, create_constraint=True),
            server_default="user",
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    """Drop the role and the blocking flag."""
    op.drop_column("users", "is_active")
    op.drop_column("users", "role")
