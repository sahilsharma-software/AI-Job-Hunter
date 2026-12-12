"""add resume library and versions with legacy resume backfill
Revision ID: 565f52124cbb
Revises: 4d9a2c7e1b60
"""
from pathlib import Path
import hashlib
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
revision: str = "565f52124cbb"
down_revision: Union[str, Sequence[str], None] = "4d9a2c7e1b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
def upgrade() -> None:
    # ---------------------------------------------------------
    # 1. Create resume library tables
    # ---------------------------------------------------------
    op.create_table(
        "resumes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "category",
            sa.String(length=100),
            server_default="general",
            nullable=False,
        ),
        sa.Column(
            "is_archived",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_resumes_candidate_id",
        "resumes",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        "ix_resumes_id",
        "resumes",
        ["id"],
        unique=False,
    )
    op.create_table(
        "resume_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=1000), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column(
            "mime_type",
            sa.String(length=100),
            server_default="application/pdf",
            nullable=False,
        ),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "is_current",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "resume_id",
            "version_number",
            name="uq_resume_version_number",
        ),
    )
    op.create_index(
        "ix_resume_versions_id",
        "resume_versions",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_resume_versions_resume_id",
        "resume_versions",
        ["resume_id"],
        unique=False,
    )
    # ---------------------------------------------------------
    # 2. Add exact resume version reference to applications
    # ---------------------------------------------------------
    op.add_column(
        "applications",
        sa.Column("resume_version_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_applications_resume_version_id",
        "applications",
        ["resume_version_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_applications_resume_version_id_resume_versions",
        "applications",
        "resume_versions",
        ["resume_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    # ---------------------------------------------------------
    # 3. Backfill existing candidate resume files
    # ---------------------------------------------------------
    connection = op.get_bind()
    # Migration file:
    # backend/migrations/versions/<migration>.py
    backend_root = Path(__file__).resolve().parents[2]
    storage_root = (backend_root / "uploads" / "resumes").resolve()
    candidates = connection.execute(
        sa.text("""
            SELECT
                id,
                backend_resume_path,
                ai_resume_path
            FROM candidates
            WHERE backend_resume_path IS NOT NULL
               OR ai_resume_path IS NOT NULL
            ORDER BY id
        """)
    ).mappings().all()
    for candidate in candidates:
        candidate_id = candidate["id"]
        legacy_resumes = (
            (
                "backend",
                "Backend Resume",
                candidate["backend_resume_path"],
            ),
            (
                "ai",
                "AI Resume",
                candidate["ai_resume_path"],
            ),
        )
        for category, resume_name, stored_path in legacy_resumes:
            if not stored_path:
                continue
            path = Path(stored_path)
            if not path.is_absolute():
                path = backend_root / path
            try:
                resolved_path = path.resolve(strict=True)
            except (OSError, RuntimeError, ValueError) as exc:
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} cannot be resolved."
                ) from exc
            if (
                resolved_path == storage_root
                or storage_root not in resolved_path.parents
            ):
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} is outside managed resume storage."
                )
            if not resolved_path.is_file():
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} is not a regular file."
                )
            if resolved_path.suffix.lower() != ".pdf":
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} is not a PDF."
                )
            content = resolved_path.read_bytes()
            if not content.startswith(b"%PDF-"):
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} has an invalid PDF signature."
                )
            file_size = len(content)
            if file_size == 0:
                raise RuntimeError(
                    f"Legacy {category} resume for candidate "
                    f"{candidate_id} is empty."
                )
            sha256 = hashlib.sha256(content).hexdigest()
            relative_path = resolved_path.relative_to(
                backend_root
            ).as_posix()
            # Create the logical resume record.
            resume_id = connection.execute(
                sa.text("""
                    INSERT INTO resumes (
                        candidate_id,
                        name,
                        category
                    )
                    VALUES (
                        :candidate_id,
                        :name,
                        :category
                    )
                    RETURNING id
                """),
                {
                    "candidate_id": candidate_id,
                    "name": resume_name,
                    "category": category,
                },
            ).scalar_one()
            # Preserve the existing PDF as Version 1.
            connection.execute(
                sa.text("""
                    INSERT INTO resume_versions (
                        resume_id,
                        version_number,
                        file_path,
                        original_filename,
                        file_size,
                        mime_type,
                        sha256,
                        is_current
                    )
                    VALUES (
                        :resume_id,
                        1,
                        :file_path,
                        :original_filename,
                        :file_size,
                        'application/pdf',
                        :sha256,
                        TRUE
                    )
                """),
                {
                    "resume_id": resume_id,
                    "file_path": relative_path,
                    "original_filename": resolved_path.name,
                    "file_size": file_size,
                    "sha256": sha256,
                },
            )
def downgrade() -> None:
    op.drop_constraint(
        "fk_applications_resume_version_id_resume_versions",
        "applications",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_applications_resume_version_id",
        table_name="applications",
    )
    op.drop_column(
        "applications",
        "resume_version_id",
    )
    op.drop_index(
        "ix_resume_versions_resume_id",
        table_name="resume_versions",
    )
    op.drop_index(
        "ix_resume_versions_id",
        table_name="resume_versions",
    )
    op.drop_table("resume_versions")
    op.drop_index(
        "ix_resumes_id",
        table_name="resumes",
    )
    op.drop_index(
        "ix_resumes_candidate_id",
        table_name="resumes",
    )
    op.drop_table("resumes")
