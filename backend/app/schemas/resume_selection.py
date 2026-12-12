from pydantic import BaseModel, Field
class ResumeScore(BaseModel):
    available: bool
    score: float | None
    matched_skills: list[str]
    missing_skills: list[str]
    error: str | None
class ResumeOptionScore(BaseModel):
    resume_id: int
    version_id: int | None
    name: str
    category: str
    version_number: int | None
    available: bool
    score: float | None
    matched_skills: list[str]
    missing_skills: list[str]
    error: str | None
class ResumeSelectionResponse(BaseModel):
    candidate_id: int
    job_id: int
    required_skills: list[str]
    recommendation: str
    selection_status: str
    reason: str
    backend_resume: ResumeScore
    ai_resume: ResumeScore
    resume_options: list[ResumeOptionScore] = Field(default_factory=list)
    recommended_resume_id: int | None = None
    recommended_version_id: int | None = None
