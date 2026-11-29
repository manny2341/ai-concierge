# AI Concierge Property Assistant

AI-powered concierge SaaS for hotels, student accommodations, estate agents, and property management companies. Guests chat instead of filling forms; the assistant recommends the right room and books the viewing.

**Status:** MVP feature-complete, tested, and deployed to Vercel and Railway.
Hosted authentication, private R2 storage, email delivery, and Sentry monitoring
are configured. A real-provider CI evaluation passed on 29 November 2026; production
provider checks and Stripe checkout remain before accepting paying customers.

All ten roadmap phases are built — 170 backend tests and 28 frontend tests pass.
Guests can request a human follow-up, staff get a durable priority inbox, confirmed
viewings export to any calendar, and the dashboard provides a no-PII pilot report.
The [29 November 2026 AI evaluation](https://github.com/manny2341/ai-concierge/actions/runs/46248809724)
used Claude Sonnet 4.6 and OpenAI text-embedding-3-small and passed 17/17 fixed
cases (12 groundedness, 5 abstention; 90% gate). The [JSON report](https://github.com/manny2341/ai-concierge/actions/runs/46248809724/artifacts/15305193462)
is attached to the run. This is one small, fixed test set with lexical scorers,
not a general accuracy or production-readiness measure. GitHub Actions secrets
do not configure the deployed app; its provider settings and end-to-end behaviour
still need separate verification.

See [`docs/go-live.md`](docs/go-live.md) for exactly what remains, what is
already done, and which items need credentials only the owner can supply.
[`docs/roadmap.md`](docs/roadmap.md) has the original delivery plan.

---

## Documentation

| Doc | Purpose |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Product requirements, MVP scope, user stories, success metrics |
| [`docs/TRD.md`](docs/TRD.md) | Technical stack, API surface, non-functional requirements |
| [`docs/database-design.md`](docs/database-design.md) | Postgres schema, ERD, RLS, migrations |
| [`docs/architecture.md`](docs/architecture.md) | System diagram, request flows, RAG pipeline, auth model |
| [`docs/roadmap.md`](docs/roadmap.md) | Phased delivery plan with acceptance gates |
| [`docs/go-live.md`](docs/go-live.md) | **Demo → production readiness: what is done, what is left, what needs credentials** |
| [`docs/deployment.md`](docs/deployment.md) | Provisioning checklist for Railway, Vercel, R2 |
| [`docs/runbooks/`](docs/runbooks/) | LLM outage, DB failover, secret rotation, GDPR requests |
| [`docs/operations.md`](docs/operations.md) | Monitoring, alerting, and what on-call means here |
| [`docs/legal/`](docs/legal/) | Privacy policy, terms, DPA and sub-processor drafts (unreviewed) |
| [`infra/`](infra/) | Railway, Vercel and R2 configuration |

## Stack (summary)

- **Frontend:** Next.js 15 + React 19 + TypeScript + Tailwind + shadcn/ui — deployed on Vercel
- **Backend:** Python 3.12 + FastAPI + SQLAlchemy + Alembic — deployed on Railway
- **Database:** PostgreSQL 16 + pgvector
- **Queue:** Redis + Celery
- **LLM:** Anthropic Claude (Sonnet 4.6 chat, Haiku 4.5 classification)
- **Embeddings:** OpenAI `text-embedding-3-small`
- **Auth:** Supabase Auth (JWT verified by backend via JWKS)
- **Storage:** Cloudflare R2 (S3-compatible)
- **Observability:** Sentry + OpenTelemetry → Axiom

## Repo layout

```
ai-concierge/
├── docs/           Product + technical documentation
├── frontend/       Next.js dashboard, marketing site, chat widget
├── backend/        FastAPI service (API, chat, RAG, recommendations)
├── infra/          Docker, deploy configs, GitHub Actions
├── docker-compose.yml
└── README.md
```

## Getting started

Prereqs: Docker Desktop, Node 22.22.2 (or another version allowed by `frontend/package.json`) + pnpm 9, and optionally Python 3.12 for local backend commands.

```bash
# 1. Copy env files
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# 2. Boot everything (postgres · redis · backend · celery worker · frontend)
docker compose up --build
# frontend:      http://localhost:3001
# backend health: http://localhost:8080/api/v1/health/live
# API docs:      http://localhost:8080/api/v1/docs
# postgres:      localhost:5433 (concierge / concierge_dev)
# redis:         localhost:6379
#
# NOTE: host ports remapped (3001, 8080, 5433) to avoid clashing with your
# other local services on 3000, 8000, and 5432.
```

### Common commands (via Makefile)

```bash
make up              # start services
make down            # stop services
make logs            # tail logs
make test            # run backend + frontend tests
make lint            # ruff · black · mypy · eslint · tsc
make format          # auto-fix
make db-shell        # psql shell
make install-hooks   # install pre-commit hooks
make reembed         # re-embed documents after changing the embedding provider
make purge-dry-run   # show what data retention would delete
```

### Running without API keys

Every external provider has a local fallback, so the stack boots and the whole
test suite passes with no credentials at all:

| Unset | Falls back to | Consequence |
|---|---|---|
| `ANTHROPIC_API_KEY` | `MockLLM` | Rule-based replies. Fine for development; it does not answer factual questions. |
| `OPENAI_API_KEY` | `FakeEmbedder` | Hash-based vectors. Retrieval "works" but is not semantic. |
| `R2_*` | Local disk | Uploads do not survive a container rebuild. |
| `RESEND_API_KEY` | Logged outbox | No email is sent. |
| `SUPABASE_JWKS_URL` | Dev HS256 tokens | Local only — the app **refuses to start** in production like this. |

This is why `docs/go-live.md` exists: the fallbacks are convenient in
development and dangerous in production, so each one has to be switched over
deliberately.

### First-time local install (needed for pre-commit, editor tooling)

```bash
# Backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Frontend
cd ../frontend && pnpm install

# Pre-commit hooks
cd .. && pip install pre-commit && pre-commit install
```

## License

Proprietary — © 2026 Steady Manny. All rights reserved.
