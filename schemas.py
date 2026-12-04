"""Bound untrusted WebSocket input before any model/database work."""

from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator


class TripOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    budget: float | None = Field(default=None, ge=50, le=1_000_000)
    duration: int | None = Field(default=None, ge=1, le=30, strict=True)
    departure_date: date | None = None

    @field_validator("city")
    @classmethod
    def clean_city(cls, value):
        if value is not None:
            value = value.strip()
            if len(value) < 2 or any(ord(char) < 32 for char in value):
                raise ValueError("Enter a city name")
        return value

    @field_validator("departure_date")
    @classmethod
    def future_date(cls, value):
        if value and value < date.today():
            raise ValueError("Departure date cannot be in the past")
        return value


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["message", "reset"] = "message"
    message: StrictStr = Field(default="", max_length=4000)
    trip: TripOptions = Field(default_factory=TripOptions)

    @field_validator("message")
    @classmethod
    def trim(cls, value):
        return value.strip()
