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

## Stage 0 — Stop the bleeding (½ day) · ✅ DONE 2026-09-19

The project had **zero commits and no remote**.

> **Trap found during execution:** the enclosing git repo was `/Users/steadymanny`
> (the home directory), not the project. `git add -A` from inside `ai-concierge`
> would have staged `.ssh/`, `.claude.json` and `Library/` into a new repo.
> The project now has its own repo at `ai-concierge/.git`. If you ever run git
> commands here, confirm `git rev-parse --show-toplevel` points at the project.

- [x] Separate repo initialised at the project root.
- [x] `.gitignore` verified before staging; added `backend/uploads/` (6 uploaded files
      were exposed) and `*.local.txt`.
- [x] Initial commit — 191 files, no `.env`, no uploads, no `node_modules`.
- [x] Private remote pushed: `github.com/manny2341/ai-concierge`.
- [ ] **Protect `main` — BLOCKED.** Branch protection on private repos needs GitHub Pro
      (API returns 403). Either upgrade, make the repo public (do not — it is proprietary),
      or rely on discipline until then.

```bash
git check-ignore -v backend/.env frontend/.env.local   # must print a match for each
git add -A && git commit -m "Initial commit: AI Concierge MVP (phases 1-10)"
gh repo create ai-concierge --private --source=. --push
```

**Gate:** `git log` shows a commit; the repo is visible on the remote; `.env` files are absent from it.

---

## Stage 1 — Hard blockers (1 day) · ✅ DONE 2026-09-19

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

- [x] `_reject_insecure_production` validator added to `config.py`. In production it
      refuses to construct `Settings` when `SUPABASE_JWKS_URL` is empty, when
      `DEV_JWT_SECRET` is still the public default, or when `DEBUG` is true.
      Non-production environments keep the dev fallback untouched.
- [x] Dev-token endpoints — **already guarded**. `_dev_mode_only()` in
      `endpoints/auth.py` already blocked `/signup` and `/login` in Supabase mode.
      It returns 400 rather than 404; functionally equivalent refusal, left as-is.
- [x] `tests/test_prod_guard.py` — 7 tests covering each refusal, the correctly
      configured case, and all three non-production environments.

**Gate:** a test proves the app refuses to start in production without Supabase configured.

### 1.2 Secrets that can never be rotated casually

- [x] `KEK_BASE64` and `DEV_JWT_SECRET` generated into `SECRETS-TO-VAULT.local.txt`
      (gitignored). **Action for you: move both to a password manager and delete that
      file.** Never rotate the KEK after the first production write without a
      re-encryption migration — it makes existing guest records undecryptable.
- [x] History scanned for live credentials — clean. The only `sk-ant-...` in the tree
      is the illustrative placeholder in `deployment.md`.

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
