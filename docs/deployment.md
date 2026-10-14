# Deployment Checklist

Production stack (mirror it with isolated staging projects/resources before launch):
- **Frontend** — Vercel (Next.js 15 · Node 22 runtime)
- **Backend + worker** — Railway (Docker, `uvicorn`/`celery` from `backend/Dockerfile`)
- **Postgres 16 + pgvector** — Railway managed
- **Redis 7** — Railway managed
- **Object storage** — Cloudflare R2 (S3-compatible)
- **Errors** — Sentry
- **Domain + TLS** — Cloudflare-fronted, auto TLS

Estimated end-to-end: **~30 minutes** if all accounts are pre-provisioned.

---

## 0. Prerequisites

- [ ] Vercel account + CLI: `npm i -g vercel`
- [ ] Railway account + CLI: `npm i -g @railway/cli`
- [ ] Cloudflare account with R2 enabled
- [ ] Domain registered somewhere (Cloudflare/Namecheap/etc.)
- [ ] Sentry project (optional but recommended)
- [ ] Anthropic + OpenAI + Resend API keys ready (or run Phase 10 with mocks and swap later)

The GitHub Actions workflow expects separate `staging` and `production`
environments. Give each environment its own `RAILWAY_TOKEN`, `DATABASE_URL`,
`DATABASE_ADMIN_URL`, `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `VERCEL_PROJECT_ID`.
The names stay the same; GitHub selects the values through the job's environment.
Never put production database credentials in repository-level secrets used by staging.

## 1. Provision cloud resources

### Cloudflare R2 (image + document storage)

```bash
# In the Cloudflare dashboard:
1. R2 → Create bucket → name: ai-concierge-prod
2. Settings → Public access: Disabled
3. Manage R2 API Tokens → Create API token
   - Permissions: Object Read + Write
   - Bucket: ai-concierge-prod
   - Save the Access Key ID + Secret

# Save these four for the .env:
#   R2_ENDPOINT              (e.g. https://<account>.r2.cloudflarestorage.com)
#   R2_ACCESS_KEY_ID
#   R2_SECRET_ACCESS_KEY
#   R2_BUCKET
# Browser reads use short-lived signed URLs. Do not enable r2.dev or expose a
# public custom domain for application uploads.
```

### Railway (backend, worker, Postgres, Redis)

```bash
railway login
railway init  # or: railway link, if you already created a project

# Add managed services from the Railway dashboard:
#   + New → Database → PostgreSQL       (save DATABASE_URL from Variables tab)
#   + New → Database → Redis            (save REDIS_URL)

# Deploy the backend image from ./backend
railway up --dockerfile backend/Dockerfile --service backend

# For the worker, add another service using the same Dockerfile but with a
# different start command:
#   celery -A app.worker.celery_app worker --loglevel=info
```

### Supabase (hosted authentication)

Create a Supabase project and enable email/password authentication. Configure:

```
Site URL: https://app.your-domain.com
Redirect URL: https://app.your-domain.com/auth/confirm
```

The confirmation route verifies a token hash and then creates the matching
user/workspace row in Railway Postgres. In the Supabase email template for
**Confirm signup**, use this confirmation URL so the server can complete that
flow:

```
{{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=email
```

Save the project URL and publishable key for Vercel. The backend needs only the
project JWKS URL; never expose the Supabase service-role key to the frontend.

### Stripe (monthly subscriptions)

Create three products with recurring monthly Prices matching the public pricing
page (Starter £79/month, Growth £199/month, and Enterprise £500/month). Enable the Stripe customer
portal, then create a webhook endpoint at:

```
https://api.your-domain.com/api/v1/billing/webhooks/stripe
```

Subscribe it to `checkout.session.completed`,
`customer.subscription.updated`, `customer.subscription.deleted`, and
`invoice.payment_failed`. Store the live secret key, webhook signing secret,
and both recurring Price IDs only in Railway. The frontend never receives a
Stripe secret.

Set the following env vars on both `backend` and `worker` services in Railway:

```
ENVIRONMENT=production
LOG_LEVEL=INFO
LOG_FORMAT=json

DATABASE_URL=<from Postgres service>              # concierge_app role in prod
DATABASE_ADMIN_URL=<from Postgres service>        # postgres superuser
REDIS_URL=<from Redis service>

CORS_ORIGINS=["https://app.your-domain.com"]
PUBLIC_API_BASE=https://api.your-domain.com

LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
CHAT_MODEL=claude-sonnet-4-6
CLASSIFIER_MODEL=claude-haiku-4-5-20251001
OPENAI_API_KEY=sk-...
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIM=1536

SUPABASE_JWKS_URL=https://<project>.supabase.co/auth/v1/keys
SUPABASE_JWT_AUDIENCE=authenticated

R2_ENDPOINT=...
R2_ACCESS_KEY_ID=...
R2_SECRET_ACCESS_KEY=...
R2_BUCKET=ai-concierge-prod
R2_SIGNED_URL_TTL_SECONDS=900

STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_STARTER_PRICE_ID=price_...
STRIPE_GROWTH_PRICE_ID=price_...
STRIPE_ENTERPRISE_PRICE_ID=price_...
FRONTEND_URL=https://app.your-domain.com

RESEND_API_KEY=re_...
EMAIL_FROM=AI Concierge <concierge@your-domain.com>

# Generate this once and NEVER change it after prod ingest starts:
#   python -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
KEK_BASE64=<32-byte base64 master key>

# Generate this too:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"
DEV_JWT_SECRET=<64+ char random>

SENTRY_DSN=https://...@sentry.io/...
```

⚠️ **KEK_BASE64 is load-bearing** — if you lose it, all encrypted guest PII is unreadable. Store it in a password manager AND in Railway secrets. Rotate via a re-encryption migration (Phase 11) if compromised.

### Postgres init on Railway

```bash
# Railway’s Postgres runs as the `postgres` superuser by default. Migration 0001
# creates the `concierge_app` role and grants. Run the migration once:

railway run --service backend alembic upgrade head
```

### Vercel (frontend)

```bash
cd frontend
vercel link              # links this dir to a Vercel project
vercel env add NEXT_PUBLIC_SUPABASE_URL production
vercel env add NEXT_PUBLIC_SUPABASE_ANON_KEY production
vercel env add BACKEND_URL production     # → https://api.your-domain.com
vercel env add NEXT_PUBLIC_APP_URL production  # → https://app.your-domain.com
vercel env add NEXT_PUBLIC_SENTRY_DSN production
# Used during builds to upload source maps; keep the auth token server-only.
vercel env add SENTRY_ORG production
vercel env add SENTRY_PROJECT production
vercel env add SENTRY_AUTH_TOKEN production
vercel --prod
```

`NEXT_PUBLIC_SENTRY_DSN` enables browser, server, and edge-runtime error capture.
`SENTRY_ORG`, `SENTRY_PROJECT`, and `SENTRY_AUTH_TOKEN` enable source-map uploads
during the Vercel build. The token is not exposed to the browser. Railway's
backend and worker both use `SENTRY_DSN`.

### Domain + TLS

```
DNS records (Cloudflare / registrar):
  app.your-domain.com  CNAME  cname.vercel-dns.com
  api.your-domain.com  CNAME  <railway public domain>

Vercel:
  Project Settings → Domains → Add app.your-domain.com

Railway:
  backend service → Settings → Public Networking → Custom Domain
  → api.your-domain.com
```

TLS is auto-provisioned by both platforms via Let's Encrypt.

## 2. Post-deploy smoke test

```bash
# Backend health
curl https://api.your-domain.com/api/v1/health
# → {"status":"ok","version":"0.1.0","checks":{"database":"ok"}}

# Frontend
curl -I https://app.your-domain.com
# → HTTP/2 200

# Public chat with a real tenant slug
curl -X POST https://api.your-domain.com/api/v1/chat/session \
  -H "Content-Type: application/json" \
  -d '{"tenant_slug":"steady-manor"}'
# → 201 with session_id + session_token
```

## 3. First pilot tenant onboarding

Should require ZERO engineer involvement.

1. Owner visits `https://app.your-domain.com/signup`
2. Enters email + password + workspace name → workspace auto-provisioned
3. Optional: invites teammates via `/dashboard/team`
4. Adds first property + rooms + images
5. Uploads house rules PDF; waits for status `ready`
6. Copies the guest chat URL (`https://app.your-domain.com/c/<slug>`) into their website widget spot
7. Opens `/dashboard/analytics` to watch conversion in real time

## 4. Ongoing operations

See [`runbooks/`](runbooks/) for how to handle:
- LLM provider outage
- Database failover
- Secret rotation
- GDPR data subject requests

## 5. Rollback

Railway keeps the last N deployments; the dashboard has a "Redeploy" button on each. Vercel has an "Instant Rollback" button on any prior production deployment.

If a migration went wrong:
```bash
railway run --service backend alembic downgrade -1
```

⚠️ Downgrades that drop columns can lose data. For a schema change that turns out to be a mistake, prefer forward migrations (roll fixes forward, don't roll back).
