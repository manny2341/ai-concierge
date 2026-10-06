# Vercel (frontend)

`vercel.json` belongs at the **repo root or `frontend/`** when linking the
project — it is kept here as the reviewed source of truth; copy it to
`frontend/vercel.json` when you link.

## Project settings

| Setting | Value | Why |
|---|---|---|
| Root directory | `frontend` | The repo is a monorepo. |
| Framework preset | Next.js | — |
| Node version | 22 | Matches CI and the Dockerfile. |
| Region | `lhr1` (London) | Tenants and the Railway backend are UK/EU; a US region adds a round trip to every server render. |

`github.silent` stops Vercel commenting on every push — CI already reports.

## Why deploys are not left to Vercel's Git integration

Vercel would deploy production on every push to `main` with no gate, which is
the same problem `deploy.yml` was fixed to avoid. **Disable the Vercel Git
integration for production** and let the workflow drive it, so production stays
behind the `production` environment's approval.

Previews on pull requests are fine to leave on.

## Environment variables

Set per environment in the Vercel dashboard, not in `vercel.json` — it is
committed, so it must never hold a secret.

| Variable | Note |
|---|---|
| `NEXT_PUBLIC_APP_URL` | Public address of this app. Appears in the embed snippet tenants paste into their own sites, so it must be the real domain. |
| `BACKEND_URL` | Railway backend origin. Used by the `/api/v1/*` rewrite and by server components. |
| `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Public by design. |
| `NEXT_PUBLIC_SENTRY_DSN` | Optional. |

## Headers

Security headers are set in `frontend/next.config.ts`, not here, so they stay
with the code that depends on them — in particular the rule that permits framing
on `/c/*` for the embeddable widget while denying it everywhere else.
