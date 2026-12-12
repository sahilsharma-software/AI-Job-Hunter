from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ApplicationStatus = Literal[
    "SAVED",
    "PENDING_APPROVAL",
    "APPROVED",
    "APPLIED",
    "REJECTED",
    "FAILED",
]

ApprovalStatus = Literal[
    "NOT_REQUESTED",
    "PENDING",
    "APPROVED",
    "REJECTED",
]


class ApplicationCreate(BaseModel):
    candidate_id: int = Field(gt=0)
    job_id: int = Field(gt=0)
    resume_type: Literal["backend", "ai"] | None = None
    resume_version_id: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=2000)


class ApplicationResumeUpdate(BaseModel):
    resume_version_id: int = Field(gt=0)


class ApplicationStatusUpdate(BaseModel):
    # Generic PATCH cannot approve or mark an application as applied.
    status: Literal["PENDING_APPROVAL", "SAVED"]
    notes: str | None = Field(default=None, max_length=2000)


class SubmissionConfirmation(BaseModel):
    # Used only after the user has actually submitted the application.
    external_application_id: str | None = Field(
        default=None,
        max_length=300,
    )
    notes: str | None = Field(default=None, max_length=2000)


class ApplicationResponse(BaseModel):
    id: int
    candidate_id: int
    job_id: int
    status: ApplicationStatus
    approval_status: ApprovalStatus
    approved_at: datetime | None
    resume_type: str | None
    resume_version_id: int | None
    external_application_id: str | None
    applied_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationStatusHistoryResponse(BaseModel):
    id: int
    application_id: int
    old_status: str | None
    new_status: str
    remarks: str | None
    changed_at: datetime

    model_config = ConfigDict(from_attributes=True)