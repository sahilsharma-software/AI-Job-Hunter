from pydantic import BaseModel, Field


class ScoreBreakdown(BaseModel):
    skills: float
    role: float
    experience: float
    location: float


class JobMatchItem(BaseModel):
    job_id: int
    company: str
    title: str
    location: str | None = None
    job_url: str

    source: str
    source_allowed: bool

    match_score: float = Field(ge=0, le=100)

    meets_experience_requirement: bool

    matched_skills: list[str]
    missing_skills: list[str]

    score_breakdown: ScoreBreakdown

    eligibility_status: str
    is_eligible_for_application: bool

    rejection_reasons: list[str]
    warnings: list[str]

    possible_duplicate: bool = False
    duplicate_job_ids: list[int] = Field(default_factory=list)


class QualitySummary(BaseModel):
    ELIGIBLE: int
    REVIEW_REQUIRED: int
    REJECTED: int


class MatchingResponse(BaseModel):
    candidate_id: int
    total_jobs_evaluated: int
    quality_summary: QualitySummary
    matched_jobs: list[JobMatchItem]