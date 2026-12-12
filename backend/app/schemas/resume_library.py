
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResumeLibraryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)

    @field_validator("name", "category")
    @classmethod
    def strip_required_text(cls, value: str):
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value


class ResumeLibraryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    is_archived: bool | None = None

    @field_validator("name", "category")
    @classmethod
    def strip_optional_text(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value


class ResumeVersionResponse(BaseModel):
    id: int
    version_number: int
    original_filename: str
    file_size: int
    mime_type: str
    sha256: str | None
    is_current: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResumeLibraryResponse(BaseModel):
    id: int
    candidate_id: int
    name: str
    category: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    current_version: ResumeVersionResponse | None
    versions: list[ResumeVersionResponse]

    model_config = ConfigDict(from_attributes=True)
