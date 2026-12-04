
from pydantic import BaseModel


class ResumeScore(BaseModel):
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
