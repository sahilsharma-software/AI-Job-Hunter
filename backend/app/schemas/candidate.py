
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CandidateCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    education: str = Field(min_length=2, max_length=300)
    university: str | None = Field(default=None, max_length=300)
    graduation_year: int = Field(ge=2020, le=2040)
    cgpa: str | None = Field(default=None, max_length=20)
    skills: list[str] = Field(default_factory=list)
    experience_years: int = Field(default=0, ge=0, le=50)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)


class CandidateUpdate(CandidateCreate):
    pass


class CandidateResponse(CandidateCreate):
    id: int
    created_at: datetime
    backend_resume_path: str | None = None
    ai_resume_path: str | None = None

    model_config = ConfigDict(from_attributes=True)
