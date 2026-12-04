
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    company: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    location: str | None = None
    description: str | None = None

    job_url: str = Field(min_length=1, max_length=1000)
    source: str = Field(min_length=1, max_length=100)
    source_job_id: str | None = None

    min_experience: int | None = Field(default=None, ge=0)
    max_experience: int | None = Field(default=None, ge=0)

    employment_type: str | None = None
    is_remote: bool = False

    required_skills: list[str] = Field(default_factory=list)


class JobResponse(JobCreate):
    id: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
