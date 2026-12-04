from pydantic import BaseModel, ConfigDict, Field


class BrowserSessionApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_ids: list[str] = Field(
        default_factory=list,
        description="Field IDs the user explicitly approves for filling.",
    )