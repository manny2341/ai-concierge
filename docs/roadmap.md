# Development Roadmap — AI Concierge Property Assistant

**Version:** 0.1
**Last Updated:** 2026-07-15

---

## Delivery Model

Ten phases, each with a hard **acceptance gate**. Do not move forward until the gate passes. Each phase produces demoable output.

Estimates assume one full-stack engineer working full-time. Adjust ×0.6 for a small team, ×2 for part-time.

## Phase Overview

| # | Phase | Est. | Gate |
|---|---|---|---|
| 1 | Foundation (docs, blueprint) | 2 d | ✅ COMPLETE (this session) |
| 2 | Environment + repo scaffold | 2 d | `docker compose up` gives green health checks. |
| 3 | Database + migrations | 3 d | Schema applied; seed script populates demo tenant. |
| 4 | Auth + tenant plumbing | 3 d | Signup → dashboard shell → JWT verified end-to-end. |
| 5 | Property + room CRUD (dashboard) | 5 d | Owner can add property + rooms + facilities + images. |
| 6 | RAG pipeline (ingestion + retrieval) | 5 d | Upload PDF → chunks in DB → retrieval returns relevant chunks. |
| 7 | Chat service + LLM integration | 5 d | Guest can hold a preference-gathering conversation. |
| 8 | Recommendation engine + presentation | 4 d | Chat presents top-3 rooms with scores + reasoning. |
| 9 | Viewing requests + manager inbox | 3 d | Guest requests viewing → manager confirms → email fires. |
| 10 | Analytics + hardening + deploy | 5 d | Live pilot deployment on prod. |

**MVP total: ~37 engineering days** (~7 weeks solo, ~4 weeks for a 2-dev team).

---

## Phase 2 — Environment + Repo Scaffold

**Goal:** anyone can `git clone && docker compose up` and have a working dev environment.

**Deliverables:**
- `frontend/` Next.js 15 app scaffolded (`create-next-app`), Tailwind + shadcn init.
- `backend/` FastAPI scaffold: `app/main.py`, health endpoint, structured logging, config via pydantic-settings.
- `docker-compose.yml` — postgres + redis + backend + frontend.
- Alembic initialised.
- Pre-commit hooks: ruff, black, mypy, prettier, eslint.
- GitHub Actions: lint + typecheck + test on PR.
- `.env.example` files in both apps.

**Gate:** `docker compose up` → `GET localhost:8000/health` returns 200; `GET localhost:3000` renders landing placeholder.

---

## Phase 3 — Database + Migrations

**Deliverables:**
- Alembic migrations for every table in `database-design.md`.
- pgvector + pg_trgm + citext extensions enabled.
- SQLAlchemy models with type stubs.
- Seed script: 1 tenant, 1 owner user, 2 properties, 12 rooms, 40 facilities, 1 uploaded document (fixture).
- RLS policies applied and covered by a test.

**Gate:** integration test that inserts a room in tenant A, queries as tenant B, gets zero rows.

---

## Phase 4 — Auth + Tenant Plumbing

**Deliverables:**
- Supabase project provisioned; JWKS endpoint verified.
- Frontend: signup, login, magic link, password reset flows using `@supabase/ssr`.
- Backend: JWT verification middleware, `TenantContext` dependency, RBAC decorator.
- Invite flow (owner invites manager by email).
- Dashboard shell: sidebar, top bar, empty state pages.

**Gate:** owner signs up → creates workspace → invites manager → manager signs in → both hit `/api/v1/tenants/current` and see the same tenant JSON.

---

## Phase 5 — Property & Room CRUD

**Deliverables:**
- Dashboard pages: Properties list, Property detail (with rooms tab, docs tab, settings tab), Room detail.
- Server Actions for create/update/delete.
- Image upload direct to R2 (presigned URLs).
- Facilities picker (global catalog + tenant custom).
- Audit log wired for every mutation.

**Gate:** owner creates property → adds 3 rooms with different facilities → uploads 5 images → data visible in DB and in dashboard on refresh.

---

## Phase 6 — RAG Pipeline

**Deliverables:**
- Celery worker running.
- Document upload → R2 → Celery job → parse → chunk → embed → insert into `document_chunks`.
- Document status polling in dashboard.
- Retrieval endpoint: query → embedding → pgvector search → return top-k.
- Unit tests for chunker (edge cases: tiny doc, huge doc, non-UTF8).

**Gate:** upload a 20-page house-rules PDF → status transitions to `ready` within 60s → query "what is the pet policy?" returns the correct chunk with source metadata.

---

## Phase 7 — Chat Service + LLM

**Deliverables:**
- `/api/v1/chat/session` + `/messages` endpoints with SSE streaming.
- Public chat page at `/c/{tenant_slug}`.
- Embeddable widget: `<script src=".../widget.js" data-tenant="slug">`.
- LLMProvider abstraction with Anthropic + OpenAI implementations.
- Preference extraction (Haiku) writing to `conversations.preferences`.
- System prompts stored in `backend/app/prompts/` versioned.
- Conversation transcript viewer in dashboard.

**Gate:** guest holds an 8-turn conversation → preferences JSON is filled correctly → transcript visible in dashboard within 5 seconds of last message.

---

## Phase 8 — Recommendation Engine

**Deliverables:**
- Scoring service with all sub-scores implemented + unit tested.
- Two-stage filter (SQL) → score (Python) → reason (Haiku).
- Rich recommendation cards in widget (image, price, match %, top matching facility, "Request viewing" CTA).
- Tenant scoring config admin page (weights sliders).

**Gate:** golden test set of 20 (preference, expected top room) tuples → correct room in top-3 ≥ 85% of the time.

---

## Phase 9 — Viewing Requests + Notifications

**Deliverables:**
- Viewing request modal from widget (date/time picker, email, phone, name).
- `viewing_requests` inbox in dashboard with confirm/decline actions.
- Email notifications via Resend:
  - Manager: "New viewing request for Room 204."
  - Guest: "Viewing confirmed for 3pm Tuesday."
- ICS calendar attachment.

**Gate:** guest requests viewing → manager receives email within 30s → confirms → guest receives confirmation email with ICS attached.

---

## Phase 10 — Analytics + Hardening + Deploy

**Deliverables:**
- Analytics dashboard: enquiries per day, conversion funnel (chat → recommendation → viewing → confirmed), top facilities requested, top rooms recommended, avg score.
- Rate limiting on all public endpoints.
- PII encryption at rest verified.
- GDPR endpoints (export, delete).
- Load test: k6 script hitting 100 concurrent sessions.
- AI eval CI job passing at ≥ 90% groundedness.
- Sentry + Axiom wired.
- Runbooks in `/docs/runbooks/`: LLM outage, DB failover, secret rotation.
- Prod deploy: Vercel prod, Railway prod, R2 prod bucket, custom domain, TLS.

**Gate:** live URL accessible; smoke test passes; first pilot tenant onboarded end-to-end without engineer intervention.

---

## Post-MVP Backlog (Phase 11+)

Prioritised by expected pilot feedback:

| Priority | Feature | Effort |
|---|---|---|
| P0 | WhatsApp channel (Twilio) | 2 wk |
| P0 | Multi-language (start with FR, ES) | 1 wk |
| P1 | Slack/Teams notifications for viewing requests | 3 d |
| P1 | Custom AI persona/tone per tenant | 3 d |
| P1 | White-label + custom domain per tenant | 1 wk |
| P2 | Voice assistant (browser mic + TTS) | 3 wk |
| P2 | Virtual tour embedding (Matterport, video) | 1 wk |
| P2 | Smart pricing suggestions | 2 wk |
| P3 | Computer vision on room images (auto-tag facilities) | 3 wk |
| P3 | Native mobile apps | 8 wk |
| P3 | Payment + booking flow (Stripe) | 3 wk |

## Definition of Done — every phase

1. Code merged to `main` via reviewed PR.
2. Unit + integration tests written and passing in CI.
3. Feature demoed against gate criteria.
4. Docs updated (add ADR if a load-bearing decision changed).
5. Sentry + telemetry emit events for new flows.
6. No P0 bugs open.

## Risk Register (top 5)

| Risk | Trigger | Mitigation |
|---|---|---|
| LLM cost overrun | > £1k/mo LLM before revenue | Per-tenant token cap; kill switch; alert at 80%. |
| Poor recommendations at cold start | Pilot tenant has < 20 rooms | Fallback to "all-match filter" list when candidates < 3. |
| Slow chunker on big PDFs | 200-page policy doc | Chunk in Celery with progress checkpointing; queue priority for small docs. |
| Auth vendor lock-in | Supabase pricing changes | Auth abstraction thin; can migrate to Clerk or self-hosted in ~1 week. |
| Solo-dev bottleneck | Owner burns out mid-build | Prioritise MVP scope hard; defer every non-P0 feature. |
