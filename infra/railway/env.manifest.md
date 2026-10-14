# Railway environment variables

Every variable the backend and worker read, what it does, and what happens if
it is missing. The app refuses to start in production without the auth ones
(`app/config.py` → `_reject_insecure_production`); everything else degrades to a
local-only default, which is the dangerous case — it fails quietly.

Set these on **both** the `backend` and `worker` services. The worker ingests
documents and runs the nightly retention purge, so it needs the same database,
storage and provider access the API has.

## Required

| Variable | Value | If missing |
|---|---|---|
| `ENVIRONMENT` | `production` | Guards below do not engage. Set this first. |
| `DEBUG` | `false` | Startup is refused in production. |
| `DATABASE_URL` | Railway Postgres → Variables. **Use the `concierge_app` role, not the superuser.** | A superuser bypasses row-level security, which is the only thing isolating tenants from each other. |
| `DATABASE_ADMIN_URL` | Superuser URL | Alembic cannot create roles or extensions. |
| `REDIS_URL` | Railway Redis → Variables | Celery cannot queue; rate limiting silently no-ops. |
| `KEK_BASE64` | 32 random bytes, base64 | Guest PII cannot be encrypted or read. **Generate once and never rotate without a re-encryption migration** — changing it makes every existing guest record permanently undecryptable. |
| `DEV_JWT_SECRET` | 48+ random bytes | Startup is refused if left at the in-source default. |
| `SUPABASE_JWKS_URL` | `https://<project>.supabase.co/auth/v1/.well-known/jwks.json` | Startup is refused. Without it the backend would verify HS256 tokens with a secret that is public in the repo. |

```bash
python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"  # KEK_BASE64
python -c "import secrets; print(secrets.token_urlsafe(48))"                                   # DEV_JWT_SECRET
```

## Providers

| Variable | If missing |
|---|---|
| `ANTHROPIC_API_KEY` | Falls back to `MockLLM` — rule-based replies, no model. Guests get nonsense that looks like a product. |
| `OPENAI_API_KEY` | Falls back to `FakeEmbedder` — hash-based vectors. Retrieval returns irrelevant chunks. |
| `R2_ENDPOINT`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` | Falls back to local disk, which Railway wipes on every redeploy. **Every uploaded image and document is lost.** All four are needed. Keep the bucket private; reads are signed. |
| `RESEND_API_KEY` | Emails are logged, not sent. Viewing confirmations never reach anyone. |
| `SENTRY_DSN` | No error reporting. |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_STARTER_PRICE_ID`, `STRIPE_GROWTH_PRICE_ID`, `STRIPE_ENTERPRISE_PRICE_ID` | The billing page remains visible but checkout is disabled. All five are required to accept subscriptions safely. |

## Spend controls

| Variable | Default | Note |
|---|---|---|
| `LLM_ENABLED` | `true` | `false` stops every LLM call immediately, no redeploy. |
| `LLM_MONTHLY_TOKEN_CAP` | `0` | **0 means unlimited.** Correct for dev, wrong for production — set a real number before the pilot. Per-tenant override: `tenants.llm_monthly_token_cap`. |
| `LLM_BUDGET_WARN_RATIO` | `0.8` | Crossing it logs `llm.budget_warning`. Alert on that event. |

A cap here governs *our* accounting. Set a hard spend limit in the Anthropic
console as well — only that one is enforced by Anthropic.

## Retention

| Variable | Default | Note |
|---|---|---|
| `RETENTION_DAYS_DEFAULT` | `90` | Hard-deletes conversations and messages past this age, nightly. Per-tenant override: `tenants.conversation_retention_days`; `0` disables. |
| `AUDIT_RETENTION_DAYS` | `730` | The audit log is what an incident investigation reads. |
| `RETENTION_MAX_DELETES_PER_RUN` | `5000` | Safety rail against a mistakenly short window. |

## Other

| Variable | Note |
|---|---|
| `CORS_ORIGINS` | JSON array of app origins. The chat widget runs on tenant domains, but its requests come from inside our own iframe, so only our origins belong here. |
| `FRONTEND_URL` | Public frontend origin used for Stripe Checkout and customer-portal return URLs. |
| `R2_SIGNED_URL_TTL_SECONDS` | Private object read lifetime in seconds; defaults to `900`. |
| `UPLOAD_ROOT` | Only used when R2 is unconfigured. Leave unset in production. |
| `LOG_FORMAT` | `json` in production so logs are queryable. |

## Services to create

1. **Postgres 16** — needs `pgvector`, `pg_trgm` and `citext`. Run
   `alembic upgrade head` once with `DATABASE_ADMIN_URL`; migration 0001 creates
   the `concierge_app` role the app then connects as.
2. **Redis 7** — Celery broker and rate-limit counters.
3. **backend** — `railway.json`.
4. **worker** — `worker.json`. Note `--beat`: without it the nightly retention
   purge never runs, and the retention policy is then a document rather than a
   behaviour.
