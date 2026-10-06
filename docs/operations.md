# Operations

Written for whoever is on call. For this project that is one person, which
shapes every recommendation below: anything requiring a rota does not exist, so
the alerting has to be quiet enough to be trusted and loud enough to matter.

---

## 1. What to watch

### Uptime

| Check | Target | Interval |
|---|---|---|
| `GET {API}/api/v1/health/live` | 200 | 60s |
| `GET {API}/api/v1/health` | 200 and `"database":"ok"` | 5 min |
| `GET {APP}/` | 200 or 307 | 60s |
| `GET {APP}/widget.js` | 200 | 5 min |

`/health/live` is a liveness probe and does not touch the database — use it for
restarts. `/health` does, so a database outage shows up there and not in the
liveness check. **Do not point a restart policy at `/health`:** a database blip
would restart every API container, which fixes nothing and removes the logs you
need.

`widget.js` is on the list because it runs on tenants' own sites. If it 404s
after a bad deploy, every tenant's site shows a broken launcher and we would
otherwise hear it from them rather than from monitoring.

Any external monitor works (Better Stack, Healthchecks.io, UptimeRobot). The
requirement is that the alert reaches a channel that is actually read.

### Spend

The single highest-consequence alert in the system.

| Event | Means | Do |
|---|---|---|
| `llm.budget_warning` | A tenant crossed 80% of its monthly token cap | Check whether the traffic is genuine. Raise the cap, or let it stop. |
| `llm.budget_exhausted` | A tenant hit 100% | Their assistant is returning 429. Decide deliberately. |
| `llm.disabled` | A call was refused by the kill switch | Expected only if someone set it. Unexpected means investigate. |

Also set a hard spend limit **in the Anthropic console**. The in-app cap governs
our accounting; only the console limit is enforced by Anthropic, and only it
protects against a bug in our own counting.

### Errors and data

| Event | Means |
|---|---|
| `retention.capped` | More rows were eligible than one run deletes. Usually a mistyped retention window. Check before re-running. |
| `usage.record_failed` | Token accounting lost an increment. The cap is now under-counting. |
| `embed.document_missing` / `embed.storage_error` | Ingestion could not read an uploaded file. With R2 configured this means the object is gone; without it, the container was rebuilt. |
| `llm.*` 5xx from the provider | See [`runbooks/llm-outage.md`](runbooks/llm-outage.md). |

Logs are structured (`LOG_FORMAT=json`), so these are queryable by event name
rather than by grepping prose.

---

## 2. What on call means here

Be explicit with the pilot tenant rather than letting them assume. A realistic
statement for a single operator:

> Monitored during UK business hours, Monday to Friday. Outages outside those
> hours are addressed the next working morning. No uptime guarantee during the
> pilot.

That is defensible. An SLA that implies 24/7 response is not, and a tenant who
discovers the difference during an outage will remember it.

Decide and write down:

- [ ] Hours during which a response is promised.
- [ ] The channel a tenant reports a problem to, and who sees it.
- [ ] What counts as urgent. Suggested: the assistant is down for all tenants,
      guest data is exposed, or data is being deleted that should not be.
- [ ] What explicitly does not warrant a night-time response — a single
      tenant's cap being reached, one bad answer, a slow page.

---

## 3. Runbook drills

Each runbook should be rehearsed once while nothing is wrong. A runbook first
read during an incident is a document, not a plan.

| Runbook | Drill | Done |
|---|---|---|
| [`runbooks/llm-outage.md`](runbooks/llm-outage.md) | Set `LLM_ENABLED=false` on staging. Confirm chat returns 503 with a sensible message and the dashboard still works. | [ ] |
| [`runbooks/db-failover.md`](runbooks/db-failover.md) | Restore a backup into staging. **This is the important one** — see below. | [ ] |
| [`runbooks/secret-rotation.md`](runbooks/secret-rotation.md) | Rotate `DEV_JWT_SECRET` on staging. Do **not** rehearse rotating `KEK_BASE64`: without a re-encryption migration it permanently destroys every guest record. | [ ] |
| [`runbooks/gdpr-dsr.md`](runbooks/gdpr-dsr.md) | Run an export and an erasure against a seeded guest on staging. Time it — the legal deadline is one month. | [ ] |

### The backup restore is not optional

A backup that has never been restored is an untested assumption. Restore one
into staging and confirm:

1. Migrations are at the expected revision.
2. A tenant's rooms and conversations are present.
3. Guest email decrypts — which proves `KEK_BASE64` in the restored environment
   matches the data. **This is the failure mode that silently destroys
   everything:** the data restores, the app starts, and every guest contact
   detail is unreadable because the key was regenerated at some point.

---

## 4. Routine

**Weekly:** check the AI eval run (`.github/workflows/evals.yml`). A drop in
groundedness means a model or prompt change has degraded answers.

**Monthly:** review LLM spend against caps; confirm the nightly retention purge
is running (`retention.done` events); check for `retention.capped`.

**Quarterly:** review who has production access; confirm backups still restore;
re-read the sub-processor list against what is actually configured.

---

## 5. When something breaks

1. **Is it us or a provider?** `/health` distinguishes an application fault from
   a database one. Provider status pages cover the rest.
2. **Is guest data at risk?** If so that outranks availability. A breach has a
   72-hour notification clock; see [`legal/dpa.md`](legal/dpa.md) clause 10.
3. **Stop the bleeding before diagnosing.** `LLM_ENABLED=false` halts all model
   traffic immediately without a redeploy — use it for a runaway loop or a cost
   spike and investigate afterwards.
4. **Roll back rather than fix forward** under pressure. See
   [`deployment.md`](deployment.md) §5.
5. **Write down what happened**, even briefly. The second occurrence is much
   cheaper if the first was recorded.
