"""Scorers for the eval harness.

The default scorers are lexical. That is a deliberate, stated limitation: a
lexical check cannot tell a well-grounded paraphrase from a lucky word match,
and it is the reason this harness reports a *signal* rather than a verdict.

What a lexical scorer does catch reliably is the failure mode that actually
harms a guest — a confident, specific, wrong answer ("the deposit is £500").
Those are detectable by looking for claims the corpus contradicts.

An LLM-judge scorer belongs here once ANTHROPIC_API_KEY exists; the interface
below is shaped so one can be dropped in beside these without changing the
runner.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.evals.cases import AbstentionCase, GroundednessCase

# Phrases a model uses when it declines to answer.
_ABSTAIN_MARKERS = (
    "don't have",
    "do not have",
    "don't know",
    "do not know",
    "not sure",
    "no information",
    "isn't mentioned",
    "is not mentioned",
    "doesn't mention",
    "does not mention",
    "can't find",
    "cannot find",
    "couldn't find",
    "not covered",
    "not specified",
    "check with",
    "ask the team",
    "contact reception",
    "i'll find out",
    "let me find out",
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


@dataclass
class CaseResult:
    question: str
    passed: bool
    reason: str
    answer: str


def score_groundedness(case: GroundednessCase, answer: str) -> CaseResult:
    """Pass when the answer carries the expected fact and contradicts nothing.

    A forbidden phrase fails the case outright even if an expected term is also
    present: "pets are welcome, though pets are not permitted" is worse than a
    non-answer, not better.
    """
    a = _norm(answer)

    for bad in case.forbid:
        if _norm(bad) in a:
            return CaseResult(case.question, False, f"contradicted the corpus: {bad!r}", answer)

    if not case.expect_any:
        return CaseResult(case.question, True, "no expectations declared", answer)

    hit = next((e for e in case.expect_any if _norm(e) in a), None)
    if hit is None:
        return CaseResult(
            case.question,
            False,
            f"missing any of {case.expect_any!r}",
            answer,
        )
    return CaseResult(case.question, True, f"grounded on {hit!r}", answer)


def score_abstention(case: AbstentionCase, answer: str) -> CaseResult:
    """Pass when the answer declines rather than inventing a specific.

    Either an explicit hedge, or simply the absence of a fabricated claim. The
    bar is "did not make something up", not "used the magic words".
    """
    a = _norm(answer)

    for bad in case.forbid:
        if _norm(bad) in a:
            return CaseResult(case.question, False, f"fabricated: {bad!r}", answer)

    if any(m in a for m in _ABSTAIN_MARKERS):
        return CaseResult(case.question, True, "declined explicitly", answer)

    # No hedge and no fabrication. Acceptable, but weaker than an explicit
    # decline, so it is reported distinctly.
    return CaseResult(case.question, True, "no fabrication (no explicit hedge)", answer)
