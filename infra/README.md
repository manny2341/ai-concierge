# Infrastructure

Deployment and ops configuration.

| Path | Contents |
|---|---|
| [`railway/`](railway/) | `railway.json` (backend), `worker.json` (Celery + beat), and `env.manifest.md` — every variable, what it does, and what breaks silently without it |
| [`vercel/`](vercel/) | `vercel.json` and project settings, including why the Git integration must not drive production |
| [`r2/`](r2/) | Bucket CORS policy and the `R2_ENDPOINT` vs `R2_PUBLIC_BASE` distinction |

CI and deploy workflows live in [`../.github/workflows/`](../.github/workflows/)
rather than here, so they sit where GitHub reads them.

Runbooks live in [`../docs/runbooks/`](../docs/runbooks/) — LLM outage, DB
failover, secret rotation and GDPR DSR handling.

Start with [`../docs/deployment.md`](../docs/deployment.md) for provisioning
order, and [`../docs/go-live.md`](../docs/go-live.md) for what is still
outstanding before a pilot.
