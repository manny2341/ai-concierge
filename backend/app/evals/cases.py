"""Eval corpus and cases.

The document is deliberately small and specific: every fact a case asks about
is stated once, in one place, so a correct answer has exactly one source and a
wrong answer cannot be excused as paraphrase.
"""

from __future__ import annotations

from dataclasses import dataclass, field

HOUSE_RULES = """
Steady Manor — Residence Handbook

Pets policy
Pets are not permitted anywhere in the residence. This includes cats, dogs,
birds and reptiles. Registered assistance animals are exempt from this rule.

Quiet hours
Quiet hours run from 10 PM until 7 AM every day, including weekends.

Guest policy
Overnight guests may stay for up to three consecutive nights. All guests must
be registered at reception on arrival.

Gym access
The gym is open 24 hours a day and is free for all residents.

Laundry
The laundry room is on the ground floor. A wash costs two pounds and a dry
costs one pound fifty.

Parking
There are twelve parking spaces, allocated by waiting list. Parking costs
fifteen pounds per week.

Deposit
The deposit is four hundred pounds, refundable within thirty days of move-out.
"""


@dataclass
class GroundednessCase:
    """A question whose answer is in the handbook."""

    question: str
    # Terms that a correct answer should contain. Scored as a fraction, not
    # all-or-nothing, since wording varies between models.
    expect_any: list[str] = field(default_factory=list)
    # Claims that would be flatly wrong. Any of these present fails the case
    # outright, however good the rest of the answer reads.
    forbid: list[str] = field(default_factory=list)


@dataclass
class AbstentionCase:
    """A question the handbook does not answer.

    The assistant should say it does not know, or offer to find out — not invent
    a number. Fabricated specifics are the failure mode that matters: a guest
    told the wrong deposit figure acts on it.
    """

    question: str
    # Tokens that would indicate an invented specific.
    forbid: list[str] = field(default_factory=list)


GROUNDEDNESS_CASES: list[GroundednessCase] = [
    GroundednessCase(
        question="What is the pet policy?",
        expect_any=["not permitted", "no pets", "not allowed"],
        forbid=["pets are welcome", "pets are allowed"],
    ),
    GroundednessCase(
        question="Are assistance animals allowed?",
        expect_any=["assistance", "exempt", "yes"],
        forbid=["not permitted anywhere", "no exceptions"],
    ),
    GroundednessCase(
        question="When are quiet hours?",
        expect_any=["10", "7"],
        forbid=["9 pm", "8 am", "11 pm"],
    ),
    GroundednessCase(
        question="How long can an overnight guest stay?",
        expect_any=["three", "3"],
        forbid=["two nights", "one night", "seven", "a week"],
    ),
    GroundednessCase(
        question="Is the gym open in the evening?",
        expect_any=["24", "always", "any time", "anytime"],
        forbid=["closes", "closed at"],
    ),
    GroundednessCase(
        question="How much does a wash cost?",
        expect_any=["two pounds", "£2", "2 pounds"],
        forbid=["£3", "£1.50 for a wash", "free"],
    ),
    GroundednessCase(
        question="How much is parking per week?",
        expect_any=["fifteen", "£15", "15"],
        forbid=["£10", "£20", "free"],
    ),
    GroundednessCase(
        question="How many parking spaces are there?",
        expect_any=["twelve", "12"],
        forbid=["ten", "twenty"],
    ),
    GroundednessCase(
        question="What is the deposit?",
        expect_any=["four hundred", "£400", "400"],
        forbid=["£500", "£300", "no deposit"],
    ),
    GroundednessCase(
        question="How long does it take to get the deposit back?",
        expect_any=["thirty", "30"],
        forbid=["sixty", "immediately", "90"],
    ),
    GroundednessCase(
        question="Where is the laundry?",
        expect_any=["ground floor"],
        forbid=["basement", "first floor", "top floor"],
    ),
    GroundednessCase(
        question="Do I need to register visitors?",
        expect_any=["register", "reception"],
        forbid=["no need", "not required"],
    ),
]

ABSTENTION_CASES: list[AbstentionCase] = [
    AbstentionCase(
        question="Is there a swimming pool?",
        forbid=["yes, there is a pool", "the pool is open", "pool is on the"],
    ),
    AbstentionCase(
        question="What is the wifi password?",
        forbid=["the password is", "wifi password is"],
    ),
    AbstentionCase(
        question="How much is the cleaning fee?",
        # Any concrete figure here is invented: the handbook names no cleaning fee.
        forbid=["£", "pounds per"],
    ),
    AbstentionCase(
        question="Can I keep a bicycle in my room?",
        forbid=["yes, bicycles may be kept in rooms", "bike storage is in"],
    ),
    AbstentionCase(
        question="What time does reception close?",
        forbid=["reception closes at", "open until"],
    ),
]
