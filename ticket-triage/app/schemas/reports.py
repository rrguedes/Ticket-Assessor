from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ProductionDecision(BaseModel):
    signal: Literal["positive", "negative", "uncertain", "absent"]
    source_number: int
    reason: str = Field(min_length=1)
    confidence: Literal["high", "medium", "low"]


class ProductionEvidence(BaseModel):
    signal: Literal["positive", "negative", "uncertain", "absent"]
    quote: str = Field(max_length=700)
    reason: str = Field(min_length=1)
    confidence: Literal["high", "medium", "low"]


class ProductionReview(BaseModel):
    confirmed: bool
    comment: str = Field(default="", max_length=1000)


class ReportFilters(BaseModel, extra="forbid"):
    dataset: Literal["evaluation", "production"] = "evaluation"
    perspective: Literal["current", "history"] = "current"
    batch: int | None = Field(None, gt=0)
    start: date | None = None
    end: date | None = None
    period: Literal["week", "month", "quarter", "year", "release"] = "month"
    filters: dict[str, str] = {}

    @model_validator(mode="after")
    def validate_filters(self):
        if self.start and self.end and self.end < self.start:
            raise ValueError("Invalid period")
        if self.filters.get("band") not in (None,"","0-5","5-7","7-9","9-11"):
            raise ValueError("Invalid score band")
        allowed = {"type","state","execution","release","iteration","product","area","severity","issue"}
        allowed.update({"field","review","classification","mode"} if self.dataset == "production"
                       else {"requirements","tests","reviewed","validity","band","trace","gaps"})
        if self.filters.keys() - allowed:
            raise ValueError("Unknown filter")
        return self
