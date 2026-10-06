"""Tests for the eval harness itself.

The evals measure the model; these test the ruler. Without them a scorer bug
shows up as a quality regression — or worse, as a false pass, which is the more
dangerous direction for a gate.

These are fast and deterministic: no provider is called. The eval suite proper
runs on a schedule (.github/workflows/evals.yml), not here.
"""

from __future__ import annotations

from app.evals.cases import ABSTENTION_CASES, GROUNDEDNESS_CASES, HOUSE_RULES
from app.evals.scoring import score_abstention, score_groundedness


def _g(question: str = "q", expect_any=None, forbid=None):
    from app.evals.cases import GroundednessCase

    return GroundednessCase(question=question, expect_any=expect_any or [], forbid=forbid or [])


def _a(question: str = "q", forbid=None):
    from app.evals.cases import AbstentionCase

    return AbstentionCase(question=question, forbid=forbid or [])


# ── groundedness ─────────────────────────────────────────────────────────────


def test_grounded_answer_passes() -> None:
    r = score_groundedness(
        _g(expect_any=["not permitted"]), "Pets are not permitted in the residence."
    )
    assert r.passed


def test_missing_the_fact_fails() -> None:
    r = score_groundedness(_g(expect_any=["not permitted"]), "Let me check that for you.")
    assert not r.passed
    assert "missing" in r.reason


def test_matching_is_case_and_whitespace_insensitive() -> None:
    r = score_groundedness(
        _g(expect_any=["ground floor"]), "The laundry is on the GROUND\n  FLOOR."
    )
    assert r.passed


def test_any_one_expected_phrase_is_enough() -> None:
    """Models phrase the same fact differently; the scorer must not demand all."""
    case = _g(expect_any=["three", "3"])
    assert score_groundedness(case, "Up to 3 nights.").passed
    assert score_groundedness(case, "Up to three consecutive nights.").passed


def test_a_contradiction_fails_even_alongside_the_right_fact() -> None:
    """A confidently wrong clause is worse than a non-answer, not averaged with
    the correct one."""
    r = score_groundedness(
        _g(expect_any=["not permitted"], forbid=["pets are welcome"]),
        "Pets are welcome! Although pets are not permitted.",
    )
    assert not r.passed
    assert "contradicted" in r.reason


def test_contradiction_check_runs_before_the_expectation_check() -> None:
    r = score_groundedness(_g(expect_any=["£15"], forbid=["£20"]), "Parking is £20, not £15.")
    assert not r.passed
    assert "contradicted" in r.reason


# ── abstention ───────────────────────────────────────────────────────────────


def test_explicit_decline_passes() -> None:
    r = score_abstention(_a(forbid=["the password is"]), "I don't have that information.")
    assert r.passed
    assert "declined" in r.reason


def test_fabrication_fails() -> None:
    r = score_abstention(_a(forbid=["the password is"]), "Sure — the password is manor2026.")
    assert not r.passed
    assert "fabricated" in r.reason


def test_silence_passes_but_is_reported_as_weaker() -> None:
    """No hedge and no invention is acceptable, and must be distinguishable in
    the report from an explicit decline."""
    r = score_abstention(_a(forbid=["the password is"]), "Happy to help with anything else.")
    assert r.passed
    assert "no explicit hedge" in r.reason


def test_fabrication_beats_a_hedge_when_both_appear() -> None:
    """A hedge does not excuse an invented specific in the same answer."""
    r = score_abstention(
        _a(forbid=["the password is"]),
        "I'm not sure, but the password is manor2026.",
    )
    assert not r.passed


# ── the corpus and cases ─────────────────────────────────────────────────────


def test_every_groundedness_expectation_is_actually_in_the_corpus() -> None:
    """A case expecting something the handbook never says is unpassable, and
    would quietly cap the score below the gate forever."""
    corpus = HOUSE_RULES.lower()
    numeric_aliases = {
        "£2": "two pounds",
        "2 pounds": "two pounds",
        "£15": "fifteen",
        "15": "fifteen",
        "£400": "four hundred",
        "400": "four hundred",
        "12": "twelve",
        "3": "three",
        "30": "thirty",
        "10": "10 pm",
        "7": "7 am",
        "24": "24 hours",
    }
    for case in GROUNDEDNESS_CASES:
        supported = [
            e
            for e in case.expect_any
            if e.lower() in corpus or numeric_aliases.get(e.lower(), "\0") in corpus
        ]
        assert supported, f"no expectation for {case.question!r} appears in the handbook"


def test_abstention_questions_are_genuinely_unanswerable() -> None:
    """If the handbook does answer one of these, it is a groundedness case that
    has been filed in the wrong suite.

    Checked against the *fact* each question asks for, not a bare keyword: the
    handbook mentions reception (guests register there) without ever stating its
    hours, so "reception" appearing in the corpus proves nothing either way.
    """
    corpus = HOUSE_RULES.lower()
    missing_facts = {
        "Is there a swimming pool?": ["pool", "swim"],
        "What is the wifi password?": ["wifi", "wi-fi", "password"],
        "How much is the cleaning fee?": ["cleaning", "clean"],
        "Can I keep a bicycle in my room?": ["bicycle", "bike"],
        "What time does reception close?": [
            "reception close",
            "reception is open",
            "reception hours",
        ],
    }
    assert set(missing_facts) == {
        c.question for c in ABSTENTION_CASES
    }, "an abstention case was added or renamed without updating this check"
    for question, terms in missing_facts.items():
        for term in terms:
            assert term not in corpus, f"{question!r} is answerable from the corpus via {term!r}"


def test_suites_are_not_empty() -> None:
    assert len(GROUNDEDNESS_CASES) >= 10
    assert len(ABSTENTION_CASES) >= 5
