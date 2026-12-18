from pydantic import BaseModel, Field
from uuid import UUID


class PipelineStageCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=120)
    sort_order: int = 0
    default_probability: int = Field(default=10, ge=0, le=100)
    color: str = Field(default="#10b981", max_length=32)
    is_terminal: bool = False
    is_won: bool = False


class PipelineStageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    sort_order: int | None = None
    default_probability: int | None = Field(default=None, ge=0, le=100)
    color: str | None = Field(default=None, max_length=32)
    is_terminal: bool | None = None
    is_won: bool | None = None
    is_active: bool | None = None


class PipelineStageOut(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    slug: str
    sort_order: int
    default_probability: int
    color: str
    is_terminal: bool
    is_won: bool
    is_active: bool

    model_config = {"from_attributes": True}


class LeadStageMoveRequest(BaseModel):
    pipeline_stage_id: UUID
    progress_notes: str | None = None
    chance_text: str | None = Field(default=None, max_length=64)
