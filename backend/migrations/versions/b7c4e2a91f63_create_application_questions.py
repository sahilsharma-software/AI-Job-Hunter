
"""create application questions

Revision ID: b7c4e2a91f63
Revises: 66a68d0a3689
Create Date: 2026-12-01

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c4e2a91f63"

down_revision: Union[str, Sequence[str], None] = "66a68d0a3689"

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "application_questions",

        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            nullable=False,
        ),

        sa.Column(
            "application_id",
            sa.Integer(),
            sa.ForeignKey(
                "applications.id",
                ondelete="CASCADE",
            ),
            nullable=False,
        ),

        sa.Column(
            "question_text",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "category",
            sa.String(length=30),
            server_default="custom",
            nullable=False,
        ),

        sa.Column(
            "generated_answer",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "reviewed_answer",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "missing_information",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "confidence",
            sa.String(length=20),
            nullable=True,
        ),

        sa.Column(
            "status",
            sa.String(length=30),
            server_default="DRAFT",
            nullable=False,
        ),

        sa.Column(
            "review_notes",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_application_questions_application_id",
        "application_questions",
        ["application_id"],
    )

    op.create_index(
        "ix_application_questions_status",
        "application_questions",
        ["status"],
    )

    op.create_index(
        "ix_application_questions_id",
        "application_questions",
        ["id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_application_questions_id",
        table_name="application_questions",
    )

    op.drop_index(
        "ix_application_questions_status",
        table_name="application_questions",
    )

    op.drop_index(
        "ix_application_questions_application_id",
        table_name="application_questions",
    )

    op.drop_table("application_questions")
