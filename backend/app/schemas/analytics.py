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
    viewings_pending: int
    viewings_confirmed: int
    avg_recommendation_score: float | None
    funnel: list[FunnelStageRead]
    daily: list[SeriesPointRead]
    top_facilities: list[TopEntryRead]
    top_rooms: list[TopEntryRead]
    llm_usage: LLMUsageRead | None = None
