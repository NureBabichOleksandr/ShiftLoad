import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ExplanationCreate(BaseModel):
    """Explanation of a plan with a text sent by the client.

    POST /explanations/generate lets the LLM write the text (or uses a template).
    """

    plan_id: uuid.UUID
    text: str = Field(min_length=1, max_length=10_000)
    language: str = Field(default="uk", pattern=r"^[a-z]{2}$", description="ISO 639-1")


class ExplanationGenerate(BaseModel):
    plan_id: uuid.UUID
    language: str = Field(default="uk", pattern=r"^[a-z]{2}$", description="ISO 639-1")


class ExplanationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    explanation_id: uuid.UUID
    plan_id: uuid.UUID
    text: str
    language: str
    created_at: datetime
