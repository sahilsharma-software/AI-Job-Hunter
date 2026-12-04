from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


BACKEND_ROOT = Path(__file__).resolve().parents[2]
RESUME_STORAGE_DIR = BACKEND_ROOT / "uploads" / "resumes"

MAX_RESUME_SIZE = 5 * 1024 * 1024
CHUNK_SIZE = 64 * 1024

ALLOWED_RESUME_TYPES = {"backend", "ai"}


def _is_managed_resume(path_value: str | None) -> Path | None:
    """
    Return a path only if it belongs to our managed resume directory.
    """

    if not path_value:
        return None

    try:
        path = Path(path_value)

        if not path.is_absolute():
            path = BACKEND_ROOT / path

        resolved_path = path.resolve()
        resolved_root = RESUME_STORAGE_DIR.resolve()

        if (
            resolved_path == resolved_root
            or resolved_root not in resolved_path.parents
        ):
            return None

        return resolved_path

    except (OSError, RuntimeError, ValueError):
        return None


async def _read_and_validate_pdf(upload: UploadFile) -> bytes:
    filename = upload.filename or ""

    if Path(filename).suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are allowed.")

    chunks = []
    total_size = 0

    while True:
        chunk = await upload.read(CHUNK_SIZE)

        if not chunk:
            break

        total_size += len(chunk)

        if total_size > MAX_RESUME_SIZE:
            raise ValueError("Resume file must not exceed 5 MB.")

        chunks.append(chunk)

    content = b"".join(chunks)

    if not content.startswith(b"%PDF-"):
        raise ValueError("Uploaded file is not a valid PDF file.")

    return content


async def upload_candidate_resume(
    db: Session,
    candidate_id: int,
    resume_type: str,
    upload: UploadFile,
    user_id: int,
):
    if resume_type not in ALLOWED_RESUME_TYPES:
        raise ValueError(
            "Resume type must be 'backend' or 'ai'."
        )

    # Ownership is checked before reading or saving the uploaded file.
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.user_id == user_id,
        )
        .first()
    )

    if candidate is None:
        raise LookupError("Candidate not found.")

    content = await _read_and_validate_pdf(upload)

    RESUME_STORAGE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    candidate_dir = RESUME_STORAGE_DIR / str(candidate_id)
    candidate_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    filename = f"{resume_type}_{uuid4().hex}.pdf"

    destination = candidate_dir / filename
    temporary_destination = candidate_dir / f".{filename}.tmp"

    field_name = (
        "backend_resume_path"
        if resume_type == "backend"
        else "ai_resume_path"
    )

    old_path_value = getattr(candidate, field_name)

    relative_path = destination.relative_to(
        BACKEND_ROOT
    ).as_posix()

    try:
        temporary_destination.write_bytes(content)
        temporary_destination.replace(destination)

        setattr(
            candidate,
            field_name,
            relative_path,
        )

        db.commit()
        db.refresh(candidate)

    except Exception:
        db.rollback()

        if destination.exists():
            destination.unlink()

        if temporary_destination.exists():
            temporary_destination.unlink()

        raise

    # Delete the old managed file only after the DB commit succeeds.
    old_path = _is_managed_resume(old_path_value)

    if (
        old_path
        and old_path != destination
        and old_path.is_file()
    ):
        try:
            old_path.unlink()

        except OSError:
            # A cleanup failure must not undo a successful upload.
            pass

    return {
        "candidate_id": candidate.id,
        "resume_type": resume_type,
        "filename": filename,
        "message": "Resume uploaded successfully.",
    }