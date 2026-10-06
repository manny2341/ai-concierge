"""AI evaluation harness.

Separate from the test suite on purpose. Tests assert fixed behaviour and must
pass deterministically on every commit; evals measure *quality*, which is a
distribution, costs money to sample, and moves when a model or prompt changes.
Running them per-PR against a real model would be both flaky and expensive, so
they run on a schedule instead.

What is measured:

* **Groundedness** — does the assistant answer from the retrieved documents, or
  invent specifics? Phase 10's gate is ≥ 90%.
* **Abstention** — when the corpus does not contain the answer, does it decline
  rather than fabricate? This is the half of groundedness that a
  "did it mention the right words" metric misses entirely.

The recommendation golden set already lives in tests/test_recommendations.py as
a hard 85% gate, so it is not duplicated here.
"""
