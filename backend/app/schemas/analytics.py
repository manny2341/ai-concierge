from pydantic import BaseModel


class FunnelStageRead(BaseModel):
    label: str
    count: int


class SeriesPointRead(BaseModel):
    date: str
    count: int


class TopEntryRead(BaseModel):
    key: str
    label: str
    count: int


class LLMUsageRead(BaseModel):
    tokens_used: int
    token_cap: int  # 0 = unlimited
    enabled: bool


class AnalyticsOverviewRead(BaseModel):
    conversations: int
    conversations_last_7d: int
    recommendations: int
    viewings_total: int
    viewings_pending: int
    viewings_confirmed: int
    human_handoffs_total: int
    human_handoffs_pending: int
    viewing_request_rate: float
    viewing_confirmation_rate: float
    avg_first_response_seconds: float | None
    avg_recommendation_score: float | None
    funnel: list[FunnelStageRead]
    daily: list[SeriesPointRead]
    top_facilities: list[TopEntryRead]
    top_rooms: list[TopEntryRead]
    llm_usage: LLMUsageRead | None = None
