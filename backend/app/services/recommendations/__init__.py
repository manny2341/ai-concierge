"""Recommendation engine.

Two stages:
  1. SQL hard filter → cheap, indexed, discards obvious mismatches.
  2. Python weighted score → six sub-scores blended via per-tenant weights.

Reasoning text is generated last, using a deterministic template that names
whichever sub-scores dominated. When a real LLM is configured it takes over
that step transparently.
"""

from app.services.recommendations.engine import ScoredRoom, recommend
from app.services.recommendations.scoring import (
    DEFAULT_WEIGHTS,
    ScoreBreakdown,
    score_room,
)

__all__ = [
    "DEFAULT_WEIGHTS",
    "ScoreBreakdown",
    "ScoredRoom",
    "recommend",
    "score_room",
]
