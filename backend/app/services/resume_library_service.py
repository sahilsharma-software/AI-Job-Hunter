
import hashlib
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models.candidate import Candidate
from app.models.resume import Resume, ResumeVersion
from app.services import resume_service


def _get_owned_candidate(
    db: Session,
    candidate_id: int,
    user_id: int,
):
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

    return candidate


def _get_owned_resume(
    db: Session,
    candidate_id: int,
    resume_id: int,
    user_id: int,
    lock: bool = False,
):
    query = (
        db.query(Resume)
        .join(Candidate, Resume.candidate_id == Candidate.id)
        .filter(
            Resume.id == resume_id,
            Resume.candidate_id == candidate_id,
            Candidate.user_id == user_id,
        )
    )

    if lock:
        query = query.with_for_update()

    resume = query.first()

    if resume is None:
        raise LookupError("Resume not found.")

    return resume


def _save_resume_file(
    candidate_id: int,
    filename: str,
    content: bytes,
):
    storage_dir = resume_service.RESUME_STORAGE_DIR
    backend_root = resume_service.BACKEND_ROOT

    candidate_dir = storage_dir / str(candidate_id)
    candidate_dir.mkdir(parents=True, exist_ok=True)

    generated_filename = f"library_{uuid4().hex}.pdf"
    destination = candidate_dir / generated_filename
    temporary_destination = candidate_dir / f".{generated_filename}.tmp"

    relative_path = destination.relative_to(
        backend_root
    ).as_posix()

    try:
        temporary_destination.write_bytes(content)
        temporary_destination.replace(destination)

    except Exception:
        if temporary_destination.exists():
            temporary_destination.unlink()
        raise

    return destination, relative_path


def _serialize_version(version: ResumeVersion):
    return {
        "id": version.id,
        "version_number": version.version_number,
        "original_filename": version.original_filename,
        "file_size": version.file_size,
        "mime_type": version.mime_type,
        "sha256": version.sha256,
        "is_current": version.is_current,
        "created_at": version.created_at,
    }


def _serialize_resume(resume: Resume):
    versions = sorted(
        resume.versions,
        key=lambda item: item.version_number,
    )

    current_version = next(
        (item for item in versions if item.is_current),
        None,
    )

    return {
        "id": resume.id,
        "candidate_id": resume.candidate_id,
        "name": resume.name,
        "category": resume.category,
        "is_archived": resume.is_archived,
        "created_at": resume.created_at,
        "updated_at": resume.updated_at,
        "current_version": (
            _serialize_version(current_version)
            if current_version
            else None
        ),
        "versions": [
            _serialize_version(version)
            for version in versions
        ],
    }


async def create_library_resume(
    db: Session,
    candidate_id: int,
    user_id: int,
    name: str,
    category: str,
    upload,
):
    _get_owned_candidate(db, candidate_id, user_id)

    name = name.strip()
    category = category.strip().lower()

    if not name:
        raise ValueError("Resume name cannot be empty.")

    if not category:
        raise ValueError("Resume category cannot be empty.")

    content = await resume_service._read_and_validate_pdf(upload)

    destination, relative_path = _save_resume_file(
        candidate_id,
        upload.filename or "resume.pdf",
        content,
    )

    committed = False

    try:
        resume = Resume(
            candidate_id=candidate_id,
            name=name,
            category=category,
            is_archived=False,
        )

        db.add(resume)
        db.flush()

        version = ResumeVersion(
            resume_id=resume.id,
            version_number=1,
            file_path=relative_path,
            original_filename=Path(
                upload.filename or "resume.pdf"
            ).name[:255],
            file_size=len(content),
            mime_type="application/pdf",
            sha256=hashlib.sha256(content).hexdigest(),
            is_current=True,
        )

        db.add(version)
        db.commit()
        committed = True

        db.refresh(resume)

        return _serialize_resume(resume)

    except Exception:
        db.rollback()

        if not committed and destination.exists():
            destination.unlink()

        raise


def list_library_resumes(
    db: Session,
    candidate_id: int,
    user_id: int,
    include_archived: bool = False,
):
    _get_owned_candidate(db, candidate_id, user_id)

    query = (
        db.query(Resume)
        .options(selectinload(Resume.versions))
        .filter(Resume.candidate_id == candidate_id)
    )

    if not include_archived:
        query = query.filter(Resume.is_archived.is_(False))

    resumes = query.order_by(Resume.created_at.desc()).all()

    return [
        _serialize_resume(resume)
        for resume in resumes
    ]


def update_library_resume(
    db: Session,
    candidate_id: int,
    resume_id: int,
    user_id: int,
    update_data: dict,
):
    resume = _get_owned_resume(
        db,
        candidate_id,
        resume_id,
        user_id,
        lock=True,
    )

    if "name" in update_data:
        name = update_data["name"].strip()

        if not name:
            raise ValueError("Resume name cannot be empty.")

        resume.name = name

    if "category" in update_data:
        category = update_data["category"].strip().lower()

        if not category:
            raise ValueError("Resume category cannot be empty.")

        resume.category = category

    if "is_archived" in update_data:
        resume.is_archived = update_data["is_archived"]

    try:
        db.commit()

        db.refresh(resume)

        return _serialize_resume(resume)

    except Exception:
        db.rollback()
        raise


async def add_resume_version(
    db: Session,
    candidate_id: int,
    resume_id: int,
    user_id: int,
    upload,
):
    resume = _get_owned_resume(
        db,
        candidate_id,
        resume_id,
        user_id,
        lock=True,
    )

    if resume.is_archived:
        raise ValueError(
            "Cannot add a version to an archived resume."
        )

    content = await resume_service._read_and_validate_pdf(upload)

    destination, relative_path = _save_resume_file(
        candidate_id,
        upload.filename or "resume.pdf",
        content,
    )

    committed = False

    try:
        latest_version = (
            db.query(func.max(ResumeVersion.version_number))
            .filter(ResumeVersion.resume_id == resume.id)
            .scalar()
        ) or 0

        (
            db.query(ResumeVersion)
            .filter(
                ResumeVersion.resume_id == resume.id,
                ResumeVersion.is_current.is_(True),
            )
            .update(
                {"is_current": False},
                synchronize_session=False,
            )
        )

        version = ResumeVersion(
            resume_id=resume.id,
            version_number=latest_version + 1,
            file_path=relative_path,
            original_filename=Path(
                upload.filename or "resume.pdf"
            ).name[:255],
            file_size=len(content),
            mime_type="application/pdf",
            sha256=hashlib.sha256(content).hexdigest(),
            is_current=True,
        )

        db.add(version)
        db.commit()
        committed = True

        db.refresh(resume)

        return _serialize_resume(resume)

    except Exception:
        db.rollback()

        if not committed and destination.exists():
            destination.unlink()

        raise


def get_resume_versions(
    db: Session,
    candidate_id: int,
    resume_id: int,
    user_id: int,
):
    resume = _get_owned_resume(
        db,
        candidate_id,
        resume_id,
        user_id,
    )

    versions = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.resume_id == resume.id)
        .order_by(ResumeVersion.version_number.desc())
        .all()
    )

    return [
        _serialize_version(version)
        for version in versions
    ]
