from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.scenario import ScenarioData
from app.schemas.ticket import EvaluationResponse


class TranslatedSegment(BaseModel, extra="forbid", str_strip_whitespace=True):
    index: int
    text: str = Field(min_length=1)


class TranslatedBatch(BaseModel, extra="forbid"):
    translations: list[TranslatedSegment]


class TranslationResponse(BaseModel):
    language: Literal["pt-BR", "en-US"]
    evaluation: EvaluationResponse
    scenarios: ScenarioData | None
    cached: bool
