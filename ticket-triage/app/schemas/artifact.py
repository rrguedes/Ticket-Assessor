"""Provenance recorded when generating a localized artifact."""
from typing import Literal

from pydantic import BaseModel


class ArtifactMetadata(BaseModel):
    language: Literal["pt-BR", "en-US"]
    version: str
