"""Frozen pydantic base. Models do not accept unknown fields."""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
