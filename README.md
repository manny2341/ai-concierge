# AI Concierge Property Assistant

AI-powered concierge SaaS for hotels, student accommodations, estate agents, and property management companies. Guests chat instead of filling forms; the assistant recommends the right room and books the viewing.

**Status:** Phase 2 complete — repo scaffolded, `docker compose up` boots the dev environment. See [`docs/roadmap.md`](docs/roadmap.md) for the full delivery plan.

---

## Documentation

| Doc | Purpose |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Product requirements, MVP scope, user stories, success metrics |
| [`docs/TRD.md`](docs/TRD.md) | Technical stack, API surface, non-functional requirements |
| [`docs/database-design.md`](docs/database-design.md) | Postgres schema, ERD, RLS, migrations |
| [`docs/architecture.md`](docs/architecture.md) | System diagram, request flows, RAG pipeline, auth model |
| [`docs/roadmap.md`](docs/roadmap.md) | Phased delivery plan with acceptance gates |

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

Prereqs: Docker Desktop, Node 22 + pnpm 9 (for local frontend commands), Python 3.12 (for local backend commands, optional).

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
```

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
