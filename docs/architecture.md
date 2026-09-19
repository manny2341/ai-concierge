# System Architecture — AI Concierge Property Assistant

**Version:** 0.1 (MVP)
**Last Updated:** 2026-07-15

---

## 1. High-Level Diagram

```
                          ┌──────────────────────────────────┐
                          │      GUEST (browser / widget)    │
                          └───────────────┬──────────────────┘
                                          │  HTTPS / SSE
                                          ▼
             ┌─────────────────────────────────────────────────────┐
             │           FRONTEND (Next.js on Vercel)              │
             │  ─ Marketing site  ─ Dashboard (RSC + Actions)      │
             │  ─ Chat widget (React, embeddable via <script>)     │
             └───────────────┬─────────────────────┬───────────────┘
                             │ JWT/cookie          │ Supabase Auth
                             ▼                     ▼
             ┌───────────────────────────┐  ┌──────────────────┐
             │  BACKEND (FastAPI, Rlwy)  │  │  Supabase Auth   │
             │                           │  │  (JWKS, email)   │
             │  ┌─────────────────────┐  │  └──────────────────┘
             │  │  API Router (REST)  │  │
             │  ├─────────────────────┤  │
             │  │  Auth middleware    │──┼─── verify JWT ─────┐
             │  │  Tenant middleware  │  │                    │
             │  │  Rate limiter       │  │                    │
             │  ├─────────────────────┤  │                    │
             │  │  Chat service       │──┼─▶ LLM Provider ────┼──▶ Anthropic
             │  │  RAG service        │──┼─▶ Embedding svc ───┼──▶ OpenAI
             │  │  Recommendation eng.│  │                    │
             │  │  Property service   │  │                    │
             │  │  Viewing service    │  │                    │
             │  │  Analytics service  │  │                    │
             │  └──────────┬──────────┘  │                    │
             └─────────────┼─────────────┘                    │
                           │                                  │
             ┌─────────────┼──────────────┬───────────────────┴───────┐
             │             │              │                           │
             ▼             ▼              ▼                           ▼
     ┌───────────────┐ ┌──────────┐ ┌─────────────────┐      ┌──────────────┐
     │  Postgres 16  │ │  Redis   │ │  Cloudflare R2  │      │ Celery worker│
     │  + pgvector   │ │  (broker,│ │  (images, docs) │      │ (embeddings, │
     │  (Railway)    │ │  cache,  │ │                 │      │  summaries)  │
     │               │ │  rate)   │ │                 │      │              │
     └───────────────┘ └──────────┘ └─────────────────┘      └──────────────┘

     ┌───────────────────────────────────────────────────────┐
     │  Observability: Sentry (errors) + OTel → Axiom (traces/logs)│
     └───────────────────────────────────────────────────────┘
```

## 2. Request Flow — Guest Chat Message

```
1. Guest types a message in the widget.
2. Widget POSTs to /api/v1/chat/{session_id}/message.
3. FastAPI validates session, sets tenant context, rate-limits.
4. Chat service:
   a. Loads conversation history + extracted preferences from DB.
   b. Runs intent classification (Haiku): { greeting | preference | question | booking | other }.
   c. If "preference": extract structured slots (Haiku, JSON mode).
      Merge into conversations.preferences.
   d. If "question" or "preference": call RAG service.
      - Embed query (OpenAI embeddings).
      - pgvector similarity search filtered by tenant_id + property_id.
      - Return top-k=5 chunks with metadata.
   e. Compose prompt: system + history + retrieved context + latest message.
   f. Stream response from Sonnet 4.6 via Anthropic SDK.
   g. Persist assistant message with retrieved_chunks[], token counts.
5. If preferences complete enough, trigger recommendation engine:
   a. SQL filter: tenant + budget range + move-in date + must-have facilities.
   b. Score each candidate room using weighted model (see TRD §7).
   c. Persist top-3 in recommendations table.
   d. Assistant message includes formatted cards + reasoning.
6. SSE stream to widget; widget renders tokens + recommendation cards.
```

## 3. Request Flow — Property Owner Adds Room

```
1. Dashboard form (Server Action) submits POST /api/v1/properties/{id}/rooms.
2. Zod schema validation on the RSC side; pydantic on the API side.
3. Auth middleware verifies JWT; RBAC dependency requires role in {owner, manager}.
4. Tenant middleware sets SET LOCAL app.current_tenant_id = <tid>.
5. Property service:
   a. Inserts row into rooms with facilities junction rows.
   b. Writes audit_log entry with diff.
   c. Enqueues Celery job to re-summarise property for RAG (not per-room; batch on tenant).
6. Response: 201 + created room.
```

## 4. RAG Pipeline

### 4.1 Ingestion (async, Celery)

```
document uploaded → R2  ─┐
                          ▼
                    parser (pypdf / python-docx / plain)
                          │
                          ▼
                    chunker (recursive, ~500 tokens, 50 overlap)
                          │
                          ▼
                    embedder (OpenAI text-embedding-3-small, batched)
                          │
                          ▼
                    INSERT INTO document_chunks (embedding, content, ...)
                          │
                          ▼
                    UPDATE documents.status = 'ready'
```

### 4.2 Retrieval (sync, per query)

```
user query
   │
   ▼
   embed (OpenAI)
   │
   ▼
SELECT id, content, metadata
FROM document_chunks
WHERE tenant_id = :tid
  AND (property_id IS NULL OR property_id = :pid)
ORDER BY embedding <=> :query_embedding
LIMIT 8;
   │
   ▼
rerank (optional post-MVP): Cohere rerank-v3
   │
   ▼
return top-5 chunks with source metadata
```

### 4.3 Grounding rules (system prompt excerpt)

- "Answer only from the RETRIEVED_CONTEXT block. If the answer is not present, say so."
- "Cite the document title inline: [Source: House Rules v3]."
- "For prices, availability, or room details: use only fields from the ROOM_DATA JSON, never invent."

## 5. LLM Provider Abstraction

```python
# backend/app/services/llm/provider.py (skeleton)
class LLMProvider(Protocol):
    async def stream_chat(
        self,
        model: str,
        system: str,
        messages: list[Message],
        tools: list[Tool] | None = None,
        max_tokens: int = 1024,
    ) -> AsyncIterator[StreamEvent]: ...

    async def classify(
        self,
        model: str,
        system: str,
        input: str,
        schema: type[BaseModel],
    ) -> BaseModel: ...
```

Implementations: `AnthropicProvider` (default), `OpenAIProvider` (failover). Selected at boot from env `LLM_PROVIDER=anthropic`.

## 6. Recommendation Engine

Two-stage: **hard-filter → score**.

```python
# Stage 1: SQL hard filter (fast, indexed)
candidates = (
    session.query(Room)
    .filter(
        Room.tenant_id == tid,
        Room.is_available.is_(True),
        Room.price_amount.between(0, prefs.budget_max * 1.3),
        Room.available_from <= prefs.move_in_date,
        Room.available_until >= prefs.move_in_date,
    )
    .filter(has_all_must_have_facilities(prefs.must_have))
    .limit(50)
    .all()
)

# Stage 2: Score in Python
scored = [(room, score_room(room, prefs, tenant_weights)) for room in candidates]
top3 = sorted(scored, key=lambda x: -x[1].total)[:3]

# Stage 3: Reasoning (Haiku)
reasonings = generate_reasoning_batch(top3, prefs)
```

Scoring weights are per-tenant (`tenant_scoring_config.weights`). Sub-scores calculated per TRD §7.

## 7. Auth Model

```
┌─────────────┐   1. login (email/pw or magic link)   ┌──────────────┐
│  Frontend   │ ──────────────────────────────────────▶│  Supabase    │
│  (Next.js)  │ ◀──────────────── access_token (JWT) ──│  Auth        │
└──────┬──────┘                                        └──────────────┘
       │
       │  2. request with Authorization: Bearer <jwt>
       ▼
┌──────────────┐   3. verify signature via JWKS  ┌──────────────┐
│   Backend    │ ──────────────────────────────▶ │  Supabase    │
│   (FastAPI)  │                                 │  JWKS URL    │
│              │ ◀───────────── verified claims ─└──────────────┘
│              │
│  4. lookup users_tenants for tenant_id + role
│  5. SET LOCAL app.current_tenant_id
│  6. RBAC dependency checks role
└──────────────┘
```

**Session security:**
- Access token TTL: 15 min.
- Refresh handled by `@supabase/ssr` in RSC.
- Dashboard cookies: `SameSite=Lax`, `Secure`, `HttpOnly`.
- Chat widget: session-scoped opaque token (not a JWT) — public endpoint, no user identity needed until viewing request.

## 8. Deployment Topology

```
                       ┌────────────────────────┐
                       │  GitHub (main branch)  │
                       └────────────┬───────────┘
                                    │  push
                       ┌────────────┴───────────┐
                       ▼                        ▼
              ┌────────────────┐       ┌───────────────────┐
              │  Vercel        │       │  Railway          │
              │  ─ frontend    │       │  ─ backend (api)  │
              │  ─ preview PRs │       │  ─ celery worker  │
              │  ─ prod        │       │  ─ postgres       │
              └────────────────┘       │  ─ redis          │
                                       └───────────────────┘
                                                │
                                                ▼
                                       ┌───────────────────┐
                                       │  Cloudflare R2    │
                                       │  (bucket per env) │
                                       └───────────────────┘
```

**Environments:**
- `preview` — Vercel PR previews + shared staging backend on Railway (branch `staging`).
- `staging` — auto-deploy on merge to `main`.
- `production` — manual promote via Railway UI + Vercel promote-to-prod.

## 9. Observability

- **Errors:** Sentry SDK on both frontend + backend. Source maps uploaded on build.
- **Traces:** OpenTelemetry auto-instrumentation for FastAPI, SQLAlchemy, HTTPX. Export to Axiom or Grafana Cloud.
- **Metrics:** Custom metrics — `chat.message.latency`, `llm.tokens.in/out`, `rag.retrieval.latency`, `recommendation.score.mean`. Exposed at `/metrics` (Prometheus).
- **Logs:** Structured JSON (`structlog`) with `tenant_id`, `session_id`, `request_id` context. Piped to Axiom.
- **Alerts:**
  - p95 chat latency > 6s for 5 min → PagerDuty (post-MVP; email at MVP).
  - LLM error rate > 5% → email.
  - Postgres connection pool > 80% → email.

## 10. Failure Modes & Degradation

| Failure | Behaviour |
|---|---|
| Anthropic 5xx / rate limit | Retry once with jitter → fail over to OpenAI GPT-4o → apologise + capture email for callback. |
| Embedding API down | Chat continues without new retrievals; documents ingest queue backs up (Celery retries). |
| Postgres unavailable | Health check fails; Railway auto-restart; frontend shows maintenance banner. |
| Redis down | Rate limiter fails open (log + allow); Celery jobs queue in memory until reconnect. |
| R2 down | Image URLs 502 but chat + recommendations still work. |

## 11. Future-Proofing Hooks

Explicitly designed-in for Phase 10 features:

- **Channel abstraction** — `channel` column on `conversations`; future WhatsApp adapter writes to same table.
- **Voice** — SSE streaming already token-by-token; swap frontend for a TTS pipeline.
- **Multi-language** — all user-facing strings via `next-intl`; system prompts templatised per locale.
- **Virtual tours** — `rooms.metadata.tour_url`; widget renders iframe when present.
- **Smart pricing** — `rooms.metadata.dynamic_price` optional override; recommendation uses it if present.
- **Computer vision** — `documents` table already generic; images can be embedded via CLIP into a separate `image_chunks` table.
