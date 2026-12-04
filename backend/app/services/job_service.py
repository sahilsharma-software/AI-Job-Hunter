
from sqlalchemy.orm import Session

from app.models.job import Job
from app.schemas.job import JobCreate


# CREATE JOB
def create_job(
    db: Session,
    job_data: JobCreate
):
    new_job = Job(**job_data.model_dump())

    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    return new_job


# GET ALL JOBS WITH FILTERING AND PAGINATION
def get_all_jobs(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    company: str | None = None,
    title: str | None = None,
    location: str | None = None,
    is_remote: bool | None = None,
    employment_type: str | None = None
):
    query = db.query(Job)

    # Filter by company
    if company:
        query = query.filter(
            Job.company.ilike(f"%{company}%")
        )

    # Filter by job title
    if title:
        query = query.filter(
            Job.title.ilike(f"%{title}%")
        )

    # Filter by location
    if location:
        query = query.filter(
            Job.location.ilike(f"%{location}%")
        )

    # Filter by remote status
    if is_remote is not None:
        query = query.filter(
            Job.is_remote == is_remote
        )

    # Filter by employment type
    if employment_type:
        query = query.filter(
            Job.employment_type.ilike(
                f"%{employment_type}%"
            )
        )

    # Sorting and pagination
    return (
        query
        .order_by(Job.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# GET SINGLE JOB
def get_job_by_id(
    db: Session,
    job_id: int
):
    return (
        db.query(Job)
        .filter(Job.id == job_id)
        .first()
    )


# UPDATE JOB
def update_job(
    db: Session,
    job: Job,
    job_data: JobCreate
):
    updated_data = job_data.model_dump()

    for key, value in updated_data.items():
        setattr(job, key, value)

    db.commit()
    db.refresh(job)

    return job


# DELETE JOB
def delete_job(
    db: Session,
    job: Job
):
    db.delete(job)
    db.commit()
