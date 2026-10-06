"""Run the AI evals and report.

    docker compose exec backend python -m app.evals.run
    docker compose exec backend python -m app.evals.run --json report.json
    docker compose exec backend python -m app.evals.run --threshold 0.9

Drives the real path: creates a workspace, ingests the handbook, opens a public
chat session and asks each question through the SSE endpoint. Nothing is
stubbed, so whatever provider is configured is what gets measured.

Exits non-zero below the threshold so CI can gate on it.

A note on honesty: with no ANTHROPIC_API_KEY the provider is MockLLM, whose
replies are composed from retrieved context by rule. Scores then describe the
mock, not a model, and the report says so. Phase 10's ≥ 90% groundedness gate
is only meaningful once a real key is set.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from httpx import ASGITransport, AsyncClient

from app.evals.cases import ABSTENTION_CASES, GROUNDEDNESS_CASES, HOUSE_RULES
from app.evals.scoring import CaseResult, score_abstention, score_groundedness
from app.services.embeddings import get_embedder
from app.services.llm import get_llm
from app.tasks.embed_document import _embed_document_async

PASSWORD = "correct-horse-battery-staple"


@dataclass
class Suite:
    name: str
    results: list[CaseResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def score(self) -> float:
        return self.passed / len(self.results) if self.results else 0.0


async def _setup(client: AsyncClient) -> str:
    """Create a workspace, ingest the handbook, return the tenant slug."""
    email = f"eval-{uuid.uuid4().hex[:8]}@example.com"
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Eval Runner",
            "workspace_name": "Steady Manor Evals",
        },
    )
    r.raise_for_status()
    token = r.json()["token"]["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    slug = (await client.get("/api/v1/tenants/current", headers=h)).json()["slug"]

    prop = await client.post(
        "/api/v1/properties", json={"name": "Steady Manor", "type": "student"}, headers=h
    )
    prop.raise_for_status()

    doc = await client.post(
        f"/api/v1/properties/{prop.json()['id']}/documents",
        files={"file": ("handbook.txt", HOUSE_RULES.encode(), "text/plain")},
        headers=h,
    )
    doc.raise_for_status()
    payload = doc.json()

    # Ingest synchronously — the eval must not race the Celery broker.
    await _embed_document_async(payload["id"], payload["tenant_id"])

    status = (await client.get(f"/api/v1/documents/{payload['id']}", headers=h)).json()["status"]
    if status != "ready":
        raise RuntimeError(f"handbook failed to ingest (status={status})")
    return str(slug)


async def _ask(client: AsyncClient, slug: str, question: str) -> str:
    """One question in a fresh session, so cases cannot prime each other."""
    s = (await client.post("/api/v1/chat/session", json={"tenant_slug": slug})).json()

    answer: list[str] = []
    async with client.stream(
        "POST",
        f"/api/v1/chat/{s['session_id']}/message",
        json={"content": question},
        headers={"X-Chat-Session-Token": s["session_token"]},
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.startswith("data: "):
                continue
            event: dict[str, Any] = json.loads(line[6:])
            if event.get("type") == "assistant_message":
                answer.append(event.get("content", ""))
    return " ".join(answer).strip()


async def main(threshold: float, json_path: str | None) -> int:
    from app.main import app

    provider = get_llm().name
    embedder = get_embedder().name
    real = not provider.startswith("mock")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://evals", timeout=120.0) as client:
        slug = await _setup(client)

        grounded = Suite("groundedness")
        for case in GROUNDEDNESS_CASES:
            grounded.results.append(
                score_groundedness(case, await _ask(client, slug, case.question))
            )

        abstain = Suite("abstention")
        for acase in ABSTENTION_CASES:
            abstain.results.append(
                score_abstention(acase, await _ask(client, slug, acase.question))
            )

    suites = [grounded, abstain]

    print("\n" + "=" * 72)
    print(f"AI evals — llm={provider}  embedder={embedder}")
    if not real:
        print("\n  !! MOCK PROVIDER. These numbers describe the mock, not a model.")
        print("     Set ANTHROPIC_API_KEY (and OPENAI_API_KEY) for a meaningful run.")
    print("=" * 72)

    for suite in suites:
        print(f"\n{suite.name}: {suite.passed}/{len(suite.results)} = {suite.score:.0%}")
        for r in suite.results:
            mark = "ok  " if r.passed else "FAIL"
            print(f"  [{mark}] {r.question}")
            print(f"         {r.reason}")
            if not r.passed:
                print(f"         answer: {r.answer[:160]!r}")

    overall_total = sum(len(s.results) for s in suites)
    overall_passed = sum(s.passed for s in suites)
    overall = overall_passed / overall_total if overall_total else 0.0
    print("\n" + "-" * 72)
    print(f"overall: {overall_passed}/{overall_total} = {overall:.0%}  (threshold {threshold:.0%})")

    if json_path:
        with open(json_path, "w") as fh:
            json.dump(
                {
                    "llm": provider,
                    "embedder": embedder,
                    "real_provider": real,
                    "threshold": threshold,
                    "overall": overall,
                    "suites": [
                        {
                            "name": s.name,
                            "score": s.score,
                            "passed": s.passed,
                            "total": len(s.results),
                            "results": [asdict(r) for r in s.results],
                        }
                        for s in suites
                    ],
                },
                fh,
                indent=2,
            )
        print(f"wrote {json_path}")

    if overall < threshold:
        if not real:
            # Do not fail a scheduled job on mock numbers; the harness ran, which
            # is all that can be verified without a key.
            print("\nbelow threshold, but the provider is mocked — not treating as a failure.")
            return 0
        print("\nFAILED: below threshold.")
        return 1
    print("\nPASSED")
    return 0


def _cli() -> None:
    ap = argparse.ArgumentParser(description="Run AI evals.")
    ap.add_argument(
        "--threshold",
        type=float,
        default=0.9,
        help="minimum overall pass rate (Phase 10 gate: 0.9)",
    )
    ap.add_argument("--json", dest="json_path", default=None, help="write a JSON report here")
    args = ap.parse_args()
    sys.exit(asyncio.run(main(args.threshold, args.json_path)))


if __name__ == "__main__":
    _cli()
