
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_admin

from app.integrations.job_sources.manual_source import ManualJobSource
from app.integrations.job_sources.freehire_source import FreeHireJobSource

from app.services.job_pipeline_service import JobPipelineService


router = APIRouter(
    prefix="/job-discovery",
    tags=["Job Discovery"],
)


@router.post("/run")
def run_job_discovery(
    query: str | None = Query(default=None, max_length=300),
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    sources = [
        FreeHireJobSource(
            country="IN",
            limit=20,
        ),
        ManualJobSource(),
    ]

    pipeline = JobPipelineService(
        db=db,
        sources=sources,
    )

    return pipeline.run_pipeline(query=query)
