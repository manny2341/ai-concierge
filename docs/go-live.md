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

## Stage 1.3 — Make CI mean something (1 day) · ✅ DONE 2026-10-06

CI had failed on every push since the repo was created. Fixing it surfaced
several defects that no amount of local testing would have found, because
pytest had never once run to completion on a clean checkout.

- [x] **Backend lint/types.** 167 ruff errors and 51 mypy strict errors cleared.
      83 of the ruff errors were B008 firing on every FastAPI route — bugbear
      was never configured for dependency injection. Three were real defects:
      `LLMProvider.stream_chat` was declared in a way no implementation could
      satisfy; `anthropic_provider` read `content[0].text` and would silently
      abandon preference extraction on a non-text block (live from Stage 2.1);
      and `zip(chunks, vectors)` could drop chunks without a word.
- [x] **No frontend lockfile existed.** `pnpm install --frozen-lockfile` could
      never have passed and builds were not reproducible. Generated and committed.
- [x] **No frontend tests existed** — vitest exited 1 on every run. Added 10
      covering `apiFetch`'s header inference, 204 handling and error extraction.
- [x] **`sqlalchemy` was declared without the `[asyncio]` extra**, so greenlet
      was missing and a clean install could not import the app. The dev image had
      it transitively, which hid it. **This would have broken a fresh Railway
      deploy exactly as it broke CI.**
- [x] **`/app/uploads` was hardcoded in two places.** Now an `UPLOAD_ROOT`
      setting. Stage 2.3 has to replace this anyway, but it no longer pins the
      app to a container path.
- [x] **Tests leaked data into each other.** The cleanup fixture truncated
      `tenants, users CASCADE` and claimed that covered conversations. It did
      not: `conversations` has no FK to `tenants`, and `guests` has no FK at all,
      so guests, conversations, messages and recommendations survived every wipe.
- [x] **CI ran the application as a Postgres superuser.** `DATABASE_URL` pointed
      at the `POSTGRES_USER` role, which has `rolbypassrls` — so row-level
      security, the mechanism enforcing tenant isolation, was switched off for
      the entire suite. Twelve isolation tests failed the moment pytest got far
      enough to run them. CI now uses `concierge_app` like docker-compose does.
- [x] Added `tests/test_conversation_isolation.py`. The existing isolation test
      only ever had one tenant's conversation in the table, so it could not tell
      correct scoping from an empty table. These seed a second tenant's live
      conversation first — and they are what caught the superuser bypass.

**Gate:** ✅ CI green on both jobs. Backend 96 tests, ruff/black/mypy clean.
Frontend 10 tests, lint/tsc/build clean.

**Not done:** branch protection still needs GitHub Pro, so nothing enforces
these checks before a merge to `main` yet.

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

- [x] **Per-tenant token cap, kill switch and 80% alert implemented** (2026-10-06).
      The risk register assumed all three existed; none did, and there was no token
      accounting of any kind. Migration 0005 adds `llm_usage` (a monthly rollup per
      tenant and model, RLS-scoped), plus `tenants.llm_monthly_token_cap` and
      `tenants.llm_enabled`. `LLM_ENABLED=false` stops every call for every tenant
      without a redeploy. Crossing `LLM_BUDGET_WARN_RATIO` logs `llm.budget_warning`.
      The chat endpoint returns 429 over the cap and 503 when switched off, checked
      before the SSE response starts — raising mid-stream can only truncate it.
      Current usage is exposed on the analytics overview so the alert is actionable.
      19 tests.
- [ ] **YOURS:** set `ANTHROPIC_API_KEY`; confirm startup logs show the Anthropic
      provider, not mock.
- [ ] **YOURS: set a spend cap in the Anthropic console before the first real call.**
      The cap above limits *our* accounting; only the console limit is enforced by
      Anthropic itself. Belt and braces.
- [ ] **YOURS:** decide a default for `LLM_MONTHLY_TOKEN_CAP` (currently 0 = unlimited,
      which is the right default for dev and the wrong one for production).
- [ ] **YOURS:** hold a real 8-turn conversation; confirm preferences fill correctly
      (Phase 7 gate), and that exact token counts — not estimates — land in `llm_usage`.

### 2.2 Embeddings — requires a data migration

`FakeEmbedder` and OpenAI both produce 1536-dim vectors, so **no schema change is needed**
— but the vectors are semantically incompatible. Any chunk embedded during the demo will
retrieve nonsense once the real embedder is enabled.

- [x] **Re-embed tooling built** (2026-10-06): `app/scripts/reembed.py`, or `make reembed`.
      Walks every tenant's documents and re-runs ingestion, which replaces chunks rather
      than appending, so it is idempotent. `--tenant <uuid>` scopes it, `--dry-run` lists
      without writing, and it warns loudly if run while the fake embedder is still active.
- [ ] **YOURS:** set `OPENAI_API_KEY`.
- [ ] **YOURS:** then run `make reembed`. Until that runs, every chunk ingested during the
      demo holds hash-based vectors and retrieval over them returns nonsense.

**Gate:** Phase 6 gate re-run against real embeddings — "what is the pet policy?" returns
the correct chunk with source metadata.

### 2.3 Storage · ✅ IMPLEMENTED 2026-10-06 (needs credentials to verify)

`storage.py` was a single module whose R2 path was *"a stub for Phase 10."* It is now a
provider package matching the LLM/embedding/email pattern: `base.py`, `local.py`, `r2.py`,
with `get_storage()` selecting on configuration.

- [x] R2 backend implemented over boto3 against the S3 API. Two R2-specific details
      that are easy to get wrong: the signing region must be the literal `"auto"`, and
      the S3 endpoint is **not** a public read URL, so serving objects needs a separate
      `R2_PUBLIC_BASE` (custom domain or `r2.dev`). The backend only activates when all
      four R2 settings are present — a partial config would otherwise store references
      nobody can fetch.
- [x] boto3 is synchronous, so every call goes through `asyncio.to_thread`; blocking the
      loop in a request handler would stall every other connection in the process.
- [x] **Removed the worker's filesystem dependency.** `read_document()` on the Storage
      protocol replaces path resolution in the Celery task, which had its own hardcoded
      upload root. The API and worker share no disk in production, so the old design
      could not have worked with R2 at all.
- [x] 12 tests: 9 unit tests against moto's S3 emulation (keying, round-trip through the
      persisted URL, content types, missing objects, URLs from another bucket, validation
      before upload, failures surfacing as `StorageError`) and 3 end-to-end tests proving
      an API upload lands in the bucket and the worker ingests it from there — with an
      assertion that fails if anything touches local disk.
- [ ] **Needs real credentials to close:** set the four R2 values, upload an image, and
      confirm it survives `docker compose down && up` (and a Railway redeploy). moto
      proves the code path; only real R2 proves the account setup.
- [ ] **Deferred: presigned URLs for direct browser upload.** Uploads currently stream
      through the API, which is correct and durable but means large files cross the
      backend twice. Going direct changes the frontend upload contract (request a
      presigned PUT, upload to R2, then confirm), so it is its own task rather than part
      of this swap.

### 2.4 Email

**Correction to an earlier draft of this document:** Resend is fully implemented.
`services/email/resend_emailer.py` posts to the Resend API with attachment support,
`get_emailer()` switches to it automatically once `RESEND_API_KEY` is set, and
`services/viewings.py` already wires both the manager notification and the guest
confirmation with the ICS attachment. No code is needed here — only the key.
Phase 9's gate has still never been exercised against real delivery.

- [ ] Set `RESEND_API_KEY`; confirm the provider switches off `MockEmailer`.
- [ ] Verify SPF/DKIM on the sending domain, or confirmations land in spam.
- [ ] Run the Phase 9 gate end to end and time it.
- [ ] Send failures to Sentry — delivery currently fails silently by design, so
      a misconfigured key looks identical to success.

**Gate:** Phase 9 gate passes end-to-end with real email delivery.

---

## Stage 3 — Unbuilt deliverables (2 days, parallelisable)

### 3.1 The embeddable widget · ✅ DONE 2026-10-06

`frontend/public/` was empty — the hosted chat page worked, but the
`<script src=".../widget.js" data-tenant="slug">` embed from the Phase 7 spec did not
exist. This is how a hotel puts the product on its own site; without it the offering is
"send your guests to our URL," which is a much weaker sell.

- [x] `public/widget.js` — dependency-free, no build step. Renders into a **shadow root**:
      a host site's global `button {}` rules reaching into the widget is the most common
      way embeds break.
- [x] The iframe is created on first open, not on load. An eager iframe would start a chat
      session for every visitor who never clicks, inflating conversation counts and
      spending LLM budget per pageview.
- [x] `?embed=1` on the chat page drops the standalone chrome and adds a close button that
      posts to the parent. The widget honours messages **only** from its own origin —
      any page can postMessage into that window.
- [x] Keyboard and screen-reader support: Escape closes, `aria-expanded` tracks state,
      focus returns to the launcher. Full-screen under 480px. Honours
      `prefers-reduced-motion`. `window.AIConcierge.open()` for a tenant's own link.
- [x] **Frame headers fixed, which were a live clickjacking hole.** Nothing was set at all,
      so *the authenticated dashboard was framable by any site*. Now `frame-ancestors
      'none'` by default, with `/c/*` and `/widget.js` excluded from that rule rather than
      overriding it — Next applies the last match, which would leave an empty
      `X-Frame-Options`, and browsers disagree on whether an invalid value means "ignore"
      or "deny". Not sending it is the only unambiguous way to permit framing. Verified
      with curl against all three route classes.
- [x] Tested on a genuine third-party origin (a host page on a different port with
      deliberately hostile global CSS), plus **18 jsdom tests** in CI covering style
      isolation, lazy iframe creation, slug encoding, the origin check on postMessage,
      double-paste protection, and the keyboard path.
- [x] Dashboard → **Embed** page gives each tenant their copy-paste snippet, the optional
      attributes, and a direct link for tenants with no website.

**Note:** `frame-ancestors *` lets any site embed the public chat, which is how Intercom
and Drift work and carries little risk for an unauthenticated page. Restricting it to each
tenant's declared domains would be a hardening follow-up, and needs a domain field per
tenant first.

### 3.2 AI eval harness · ✅ BUILT 2026-10-06 (numbers meaningless until keys exist)

**Correction to an earlier draft of this document:** the golden set was *not* missing.
20 `(preference, expected_room)` tuples already live in `tests/test_recommendations.py`
behind a hard ≥85% gate (`test_golden_set_hits_top_three`). Nothing to build there.

What genuinely did not exist was a groundedness eval and a job to run it.

- [x] `app/evals/` — cases, scorers and a runner, deliberately separate from the test
      suite. Tests assert fixed behaviour and must pass on every commit; evals measure a
      distribution, cost money to sample, and move when a model or prompt changes.
- [x] **Groundedness**: 12 questions answerable only from the ingested handbook. A phrase
      that contradicts the corpus fails the case outright rather than averaging against a
      correct clause — "pets are welcome, though pets are not permitted" is worse than a
      non-answer, not better.
- [x] **Abstention**: 5 questions the corpus does *not* answer. This is the half of
      groundedness a "did it say the right words" metric misses completely, and it is the
      failure mode that actually harms a guest — being told a confident wrong deposit
      figure gets acted on.
- [x] The runner drives the real path: signup, ingest, public chat session, SSE stream.
      Nothing stubbed, each question in a fresh session so cases cannot prime each other.
      `--json` writes a report; exits non-zero below `--threshold` (default 0.9).
- [x] `.github/workflows/evals.yml` — weekly plus manual dispatch, never per-PR, and
      uploads the report as an artifact.
- [x] 13 tests for the scorers themselves. The evals measure the model; these test the
      ruler — a scorer bug would otherwise read as a quality regression, or worse as a
      false pass. One of them caught a flaw in my own case design.

**Current result: 29% overall (groundedness 0/12, abstention 5/5).** That is the mock
being measured, not a model: `MockLLM` replies from rules, so it never answers a factual
question, and it passes abstention trivially because it declines by default. The runner
detects the mock provider, says so, and does not fail the job on mock numbers — a green
run today means "the harness works".

- [ ] **YOURS:** add `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` to the repo's Actions
      secrets, then dispatch the workflow. Only then does the ≥90% gate mean anything.
- [ ] **Known limitation:** the scorers are lexical, so they cannot distinguish a
      well-grounded paraphrase from a lucky word match. An LLM-judge scorer belongs
      beside them once a key exists; `scoring.py` is shaped so one drops in without
      touching the runner.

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

1. ~~**Auth fails open in production**~~ — fixed in Stage 1.1.
2. **R2 storage is unimplemented** (Stage 2.3) — `boto3` is declared but never
   imported; Railway's disk is ephemeral, so uploads vanish on every redeploy.
   This is the only remaining piece of unwritten MVP code.
3. **Recommendation quality is unmeasured** (Stage 4) — the 85% figure was
   measured against the fake hash-based embedder and means nothing yet.
4. **Nothing has ever talked to a real provider** (Stage 2) — no real LLM call,
   no real embedding, no email actually delivered.
5. **No deployment exists** (Stage 5) — `deploy.yml` fails immediately for want
   of Railway and Vercel secrets.
