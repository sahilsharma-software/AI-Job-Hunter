
"""add is_admin to users

Revision ID: 4d9a2c7e1b60
Revises: 8f3c1d2a9b70
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4d9a2c7e1b60"
down_revision: Union[str, Sequence[str], None] = "8f3c1d2a9b70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "is_admin")
