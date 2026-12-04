"""create users and candidate ownership

Revision ID: 8f3c1d2a9b70
Revises: b7c4e2a91f63
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8f3c1d2a9b70"
down_revision: Union[str, Sequence[str], None] = "b7c4e2a91f63"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_index("ix_users_id", "users", ["id"])

    op.add_column(
        "candidates",
        sa.Column("user_id", sa.Integer(), nullable=True),
    )

    op.create_foreign_key(
        "fk_candidates_user_id_users",
        "candidates",
        "users",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_unique_constraint(
        "uq_candidates_user_id",
        "candidates",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_candidates_user_id",
        "candidates",
        type_="unique",
    )

    op.drop_constraint(
        "fk_candidates_user_id_users",
        "candidates",
        type_="foreignkey",
    )

    op.drop_column("candidates", "user_id")

    op.drop_index("ix_users_id", table_name="users")

    op.drop_table("users")