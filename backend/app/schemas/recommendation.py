from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ScoreBreakdownRead(BaseModel):
    budget: float
    room_type: float
    facilities: float
    location: float
    availability: float
    lifestyle: float
    total: float


class RecommendationRead(BaseModel):
    room_id: UUID
    room_name: str
    property_id: UUID
    property_name: str
    price_amount: str
    price_currency: str
    price_period: str
    hero_image_url: str | None
    top_facility_labels: list[str]
    breakdown: ScoreBreakdownRead
    assessed_factors: list[str]
    reasoning: str


class RecommendationsRequest(BaseModel):
    preferences: dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=3, ge=1, le=10)


class ScoringConfigRead(BaseModel):
    weights: dict[str, float]


class ScoringConfigUpdate(BaseModel):
    weights: dict[str, float]
