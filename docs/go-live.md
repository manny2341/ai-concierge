# Demo → Live: Go-Live Plan

**Status at time of writing:** all 10 roadmap phases are code-complete and 72/72 backend
tests pass, but every external integration runs on its mock path and nothing is deployed.
This document covers the gap between "runs on a laptop" and "a paying tenant depends on it."

`deployment.md` covers *provisioning* (how to create the Railway/Vercel/R2 resources).
This covers *readiness* — what must change in the code and config before that provisioning
is safe to point real users at.

**Critical path:** Stage 0 → 1 → 2 → 4 → 6. Stages 3, 5 and 7 can run in parallel.
**Realistic effort:** 8–12 working days solo.

---

## Stage 0 — Stop the bleeding (½ day) · DO THIS FIRST

The project has **zero commits and no remote**. A disk failure loses all of it.

- [ ] `git init` is already done, but there are no commits. Make the first one.
- [ ] Confirm `.gitignore` excludes `backend/.env`, `frontend/.env.local`, `backend/uploads/`,
      `node_modules/`. **Verify before the first commit** — a secret in the first commit
      lives in history forever.
- [ ] Create a **private** remote and push.
- [ ] Protect `main`: require CI to pass before merge.

```bash
git check-ignore -v backend/.env frontend/.env.local   # must print a match for each
git add -A && git commit -m "Initial commit: AI Concierge MVP (phases 1-10)"
gh repo create ai-concierge --private --source=. --push
```

**Gate:** `git log` shows a commit; the repo is visible on the remote; `.env` files are absent from it.

---

## Stage 1 — Hard blockers (1 day)

### 1.1 Auth fails open in production — fix before any deploy

`backend/app/auth/jwt.py` verifies JWTs against Supabase JWKS **only if `SUPABASE_JWKS_URL`
is set**. If it is empty, it silently falls back to HS256 using `dev_jwt_secret`, whose
default is hardcoded in `backend/app/config.py`:

```
dev_jwt_secret: str = "dev-only-secret-please-change-me-32-bytes-min"
```

There is **no startup guard**. Deploy with `ENVIRONMENT=production` and a missing
`SUPABASE_JWKS_URL` and the service boots happily in dev-auth mode — and once the repo is
pushed, that secret is public. Anyone could forge a token for any tenant and read every
guest's PII.

- [ ] Add a fail-fast validator in `config.py`: if `environment == "production"`, then
      `supabase_jwks_url` must be non-empty **and** `dev_jwt_secret` must differ from the
      default, or raise at import time.
- [ ] Make the dev-token login/signup endpoints return 404 when not in dev-auth mode.
- [ ] Add a test asserting that a production-like settings object with no JWKS URL raises.

**Gate:** a test proves the app refuses to start in production without Supabase configured.

### 1.2 Secrets that can never be rotated casually

- [ ] `KEK_BASE64` (32 bytes, base64) encrypts guest PII. **Generate once, store in a
      password manager, and never change it after the first production write** — rotating it
      without a re-encryption migration makes every existing guest record undecryptable.
- [ ] Generate a fresh `dev_jwt_secret` value even though Supabase supersedes it.
- [ ] Confirm no secret is committed: `git log -p | grep -iE "sk-|api_key|secret"` returns nothing meaningful.

```bash
python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
```

---

## Stage 2 — Swap mocks for real providers (2 days)

Each of these is a config change, not a rewrite — the abstractions are already clean.
Do them **one at a time**, verifying each before the next.

| Provider | Env var to set | Falls back to | Where |
|---|---|---|---|
| Anthropic (chat) | `ANTHROPIC_API_KEY` | `MockLLM` | `services/llm/__init__.py` |
| OpenAI (embeddings) | `OPENAI_API_KEY` | `FakeEmbedder` | `services/embeddings/__init__.py` |
| Supabase (auth) | `SUPABASE_JWKS_URL` | dev HS256 | `auth/jwt.py` |
| Cloudflare R2 | `R2_*` | local `/app/uploads` | `services/storage.py` |
| Resend (email) | `RESEND_API_KEY` | logs only | `services/viewings.py` |
| Sentry | `SENTRY_DSN` | nothing | `main.py` |

### 2.1 LLM

- [ ] Set `ANTHROPIC_API_KEY`; confirm startup logs show the Anthropic provider, not mock.
- [ ] Hold a real 8-turn conversation; confirm preferences JSON fills correctly (Phase 7 gate).
- [ ] **Set a spend cap in the Anthropic console before the first real call.** The risk
      register flags LLM cost overrun as the top risk; a cap is the only hard control.
- [ ] Implement the per-tenant token cap and kill switch the risk register assumes exists.

### 2.2 Embeddings — requires a data migration

`FakeEmbedder` and OpenAI both produce 1536-dim vectors, so **no schema change is needed**
— but the vectors are semantically incompatible. Any chunk embedded during the demo will
retrieve nonsense once the real embedder is enabled.

- [ ] Set `OPENAI_API_KEY`.
- [ ] **Re-embed every existing document.** `tasks/embed_document.py` replaces prior chunks,
      so re-triggering it per document is idempotent and safe.
- [ ] Simplest safe option for a pre-pilot system: truncate `document_chunks` and re-upload.

**Gate:** Phase 6 gate re-run against real embeddings — "what is the pet policy?" returns
the correct chunk with source metadata.

### 2.3 Storage

`services/storage.py` says the R2 upload path is *"a stub for Phase 10."* Local disk on
Railway is ephemeral — **uploads will vanish on every redeploy.** This must be implemented,
not just configured.

- [ ] Implement the R2 branch of `save` (boto3 S3-compatible client).
- [ ] Implement presigned-URL generation for direct browser upload (Phase 5 deliverable).
- [ ] Verify an uploaded image survives a container restart.

### 2.4 Email

Phase 9's gate ("manager receives email within 30s") has never actually passed — the
notification is a log line.

- [ ] Wire Resend in `services/viewings.py` for both manager and guest notifications.
- [ ] Attach the ICS file (the generator in `services/ics.py` already exists).
- [ ] Verify SPF/DKIM on the sending domain, or confirmations land in spam.
- [ ] Keep the existing "never block the caller on errors" behaviour, but log failures to Sentry.

**Gate:** Phase 9 gate passes end-to-end with real email delivery.

---

## Stage 3 — Unbuilt deliverables (2 days, parallelisable)

### 3.1 The embeddable widget does not exist

`frontend/public/` is empty. The hosted chat page at `/c/[slug]` works; the
`<script src=".../widget.js" data-tenant="slug">` embed from the Phase 7 spec was never built.

This matters commercially: it is how a hotel puts the product on their own site. Without it
the offering is "send your guests to our URL," which is a much weaker sell.

- [ ] Build `widget.js`: injects a styled iframe pointing at `/c/{slug}`, handles open/close
      and mobile viewport.
- [ ] Configure CORS and frame-ancestors to allow embedding on tenant domains.
- [ ] Test on a third-party page.

### 3.2 AI eval CI job

Phase 10 requires an eval job at ≥90% groundedness. No eval files exist.

- [ ] Build the golden set of 20 `(preference, expected room)` tuples the Phase 8 gate assumes.
- [ ] Add a groundedness eval — does the answer cite retrieved chunks, or hallucinate?
- [ ] Add as a CI job. Run against real providers on a schedule, not per-PR, to control cost.

---

## Stage 4 — Re-validate quality against real providers (1 day)

**Phase 8's 85% top-3 accuracy gate was measured against the fake hash-based embedder.**
That number currently says nothing about real-world recommendation quality. This is the
single biggest unknown in the project.

- [ ] Re-run the Phase 8 golden-set gate with real embeddings. Expect the score to move.
- [ ] Re-tune scoring weights if it regresses.
- [ ] Run the k6 load test (`load-test/chat.js`) at 100 concurrent sessions against staging,
      not production. Watch p95 latency and LLM spend.
- [ ] Confirm the cold-start fallback fires when a tenant has <3 candidate rooms.

**Gate:** ≥85% top-3 accuracy with real embeddings, and the load test passes without errors.

---

## Stage 5 — Deploy (1 day)

Follow `deployment.md` for provisioning. Additions it does not cover:

- [ ] Stand up a **staging** environment first. Do not let production be the first real deploy.
- [ ] `infra/railway/`, `infra/vercel/`, `infra/r2/` are empty directories — either populate
      them with the real configs or delete them so they stop implying coverage that isn't there.
- [ ] `deploy.yml` triggers on every push to `main` with no manual approval gate. Add one,
      or require staging to pass first.
- [ ] Run Alembic migrations against prod once, per `deployment.md` §1.
- [ ] Configure automated Postgres backups **and restore one into staging to prove it works.**
      An untested backup is not a backup.
- [ ] Wire Sentry and confirm a test exception arrives.

**Gate:** the smoke test in `deployment.md` §2 passes against the live URL.

---

## Stage 6 — Legal and pilot readiness (1–2 days)

This product stores guest PII and makes automated recommendations. That carries obligations
beyond the code.

- [ ] **Privacy policy and terms** published and linked from the chat widget.
- [ ] A GDPR lawful basis for processing guest data, and a data processing agreement with
      the pilot tenant — you are their processor.
- [ ] Verify the export and delete endpoints work end-to-end against production data,
      and follow `runbooks/gdpr-dsr.md` once as a drill.
- [ ] Disclose AI use to guests in the chat UI.
- [ ] Confirm sub-processors (Anthropic, OpenAI, Supabase, Cloudflare, Resend) are listed.
- [ ] Decide the data retention window and implement deletion for it.

---

## Stage 7 — Operations (ongoing)

- [ ] Uptime monitoring on `/api/v1/health/live` with alerting to a channel you actually read.
- [ ] Alert at 80% of the LLM spend cap, as the risk register specifies.
- [ ] Dry-run each runbook once — `llm-outage.md`, `db-failover.md`, `secret-rotation.md` —
      before you need them under pressure.
- [ ] Define what "on call" means for a solo operator, and what the pilot tenant is promised.
- [ ] Update `README.md` — it still says "Phase 2 complete."

---

## Summary of true blockers

Everything else is sequencing. These four will bite:

1. **Auth fails open in production** (Stage 1.1) — a security hole, not a config task.
2. **R2 storage is unimplemented** (Stage 2.3) — uploads vanish on redeploy.
3. **Recommendation quality is unmeasured** (Stage 4) — the 85% figure is against fake vectors.
4. **Email has never been sent** (Stage 2.4) — the Phase 9 gate never actually passed.
