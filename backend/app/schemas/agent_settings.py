
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentSettingsCreate(BaseModel):
    candidate_id: int = Field(gt=0)

    auto_submit_enabled: bool = False

    # Required: candidate must choose this value.
    daily_application_limit: int = Field(
        ge=1,
        le=50,
    )

    minimum_match_score: float = Field(
        default=75.0,
        ge=0,
        le=100,
    )

    require_approval_for_unknown_questions: bool = True

    allowed_job_sources: list[str] = Field(
        default_factory=list,
    )


class AgentSettingsUpdate(BaseModel):
    # All fields are optional for partial updates.
    auto_submit_enabled: bool | None = None

    daily_application_limit: int | None = Field(
        default=None,
        ge=1,
        le=50,
    )

    minimum_match_score: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    require_approval_for_unknown_questions: bool | None = None

    allowed_job_sources: list[str] | None = None

    @model_validator(mode="after")
    def reject_explicit_nulls(self):
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(
                    f"{field_name} cannot be null"
                )
        return self


class AgentSettingsResponse(BaseModel):
    id: int
    candidate_id: int
    auto_submit_enabled: bool
    daily_application_limit: int
    minimum_match_score: float
    require_approval_for_unknown_questions: bool
    allowed_job_sources: list[str]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
