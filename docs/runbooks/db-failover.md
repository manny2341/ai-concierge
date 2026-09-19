# Runbook — Database failover

**Symptom:** `/api/v1/health` shows `checks.database = error`, all mutating endpoints return 5xx.

## 1. Confirm

```bash
railway logs --service backend --tail 100 | grep -i "postgres\|psycopg"
railway logs --service postgres --tail 100
```

If Postgres itself is down:

## 2. Restart Postgres

Railway → Postgres service → **Restart**. Managed service restarts usually take < 60s.

If the restart doesn't help, escalate to Railway support via the dashboard chat — they can rescue the volume.

## 3. Recover from backup

Railway takes daily backups. Restore from the dashboard:

1. Postgres service → **Backups** → pick most recent
2. Restore into a **new** service (never overwrite the running one)
3. Update `DATABASE_URL` on backend + worker to point at the new service
4. Redeploy backend + worker

Data loss = time between last backup and now. Log the window; ask affected tenants to re-submit any lost viewings.

## 4. RLS role rebuild

If restore comes up but `concierge_app` role is missing, re-run migration 0001 (it's idempotent):

```bash
railway run --service backend alembic upgrade head
```

## 5. Post-recovery smoke

```bash
curl https://api.your-domain.com/api/v1/health
```

Expect `{"status":"ok","checks":{"database":"ok"}}`.
