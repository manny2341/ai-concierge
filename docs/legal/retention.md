# Data retention

What is deleted, when, and what the code actually does. Written so a tenant's
compliance question can be answered from one page.

| Data | Window | Mechanism |
|---|---|---|
| Conversations and messages | **90 days** (per-tenant override; `0` disables) | Hard delete, nightly |
| Recommendations | With their conversation | Cascade |
| Guests | Not deleted by the purge | Erased on DSR request only — see below |
| Viewing requests | Not deleted by the purge | [DECIDE A WINDOW] |
| Documents and images | Until the tenant deletes them | Tenant-controlled |
| Audit log | **730 days** | Hard delete, nightly |
| LLM usage counters | Not deleted | Aggregate token counts; no personal data |

## Configuration

| Setting | Default |
|---|---|
| `RETENTION_DAYS_DEFAULT` | 90 |
| `tenants.conversation_retention_days` | NULL → use the default; `0` → never purge |
| `AUDIT_RETENTION_DAYS` | 730 |
| `RETENTION_MAX_DELETES_PER_RUN` | 5000 |

Runs nightly at 02:30 UTC via Celery beat. By hand:

```bash
make purge-dry-run   # report only
make purge           # delete
```

## Why guests are not purged on a timer

A guest row can be referenced by a viewing request, which is a business record
the tenant may legitimately need after the transcript is gone — "did this person
visit in March" is a reasonable question six months later.

Guest erasure is therefore an explicit, audited act through the DSR endpoint
(`/api/v1/gdpr/delete`, runbook at [`../runbooks/gdpr-dsr.md`](../runbooks/gdpr-dsr.md))
rather than a side effect of a timer.

**This is a decision, not an oversight, and it is the one most likely to need
changing after legal review.** Keeping a guest's name and encrypted contact
details indefinitely because a viewing request points at them is defensible only
if there is a stated business reason and a stated outer limit. There is currently
no outer limit. Pick one.

## The safety rail

A run deletes at most `RETENTION_MAX_DELETES_PER_RUN` conversations per tenant.
Beyond that it logs `retention.capped` and leaves the rest for the next run.

This exists because the window is tenant-configurable: a tenant who types `1`
instead of `100` would otherwise destroy their entire history in one
transaction. A capped run with a warning is recoverable; a completed one is not.

## What is not covered

- **Database backups.** A deleted conversation persists in backups until those
  age out. State the backup retention period here once backups are configured,
  because a DSR erasure claim is not complete without it.
- **Provider-side retention.** Anthropic and Resend have their own retention
  for data sent to them. Check their current terms and record the periods here;
  "we delete after 90 days" is incomplete if a sub-processor keeps it longer.
- **Sentry.** If error reports capture request bodies, they capture guest
  messages, on Sentry's own retention schedule. Verify scrubbing before enabling
  it in production.
