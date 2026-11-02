"""Memory controls accept preferences/versions, never browser-authored stored turns."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0)
    text_size: Literal["standard", "large"] = "standard"


class MemoryDelete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)


class MemoryOut(BaseModel):
    enabled: bool = False
    version: int = 0
    expires_at: datetime | None = None
    text_size: Literal["standard", "large"] = "standard"
    turns: list[dict[str, Any]] = Field(default_factory=list)
    episodes: list[dict[str, Any]] = Field(default_factory=list)
    source_changed: bool = False
    source_unavailable: bool = False
