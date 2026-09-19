# Runbook — Secret rotation

## API keys (Anthropic, OpenAI, Resend, Supabase, Sentry)

Zero-downtime rotation because each key is read fresh from env on each `get_*()` call in the code, but `get_*()` caches within a process. So the flow is:

1. Provision the new key alongside the old one at the provider.
2. Update the env var in Railway (backend + worker).
3. `railway restart --service backend --service worker` — forces the process to reload settings.
4. Watch Sentry for a few minutes; if quiet, revoke the old key at the provider.

## Supabase JWT verification

New JWKS keys are published automatically; you only need to rotate `SUPABASE_JWKS_URL` if the whole project rotates.

## Database passwords

1. Railway → Postgres service → Reset password.
2. Update `DATABASE_URL` + `DATABASE_ADMIN_URL` on backend + worker.
3. Restart.

Sessions with a stale connection get one connection error, then reconnect. Front-end retries mask this.

## KEK_BASE64 — the master key

⚠️ **Rotating this is not zero-downtime.** All encrypted guest PII (`guests.email_encrypted`, `guests.phone_encrypted`) is wrapped with the current KEK-derived DEK. To rotate:

1. Add `KEK_BASE64_NEW` alongside `KEK_BASE64_OLD`.
2. Write a one-off migration script (planned for Phase 11) that:
   - For each tenant, unwraps DEK with `KEK_BASE64_OLD`
   - Rewraps with `KEK_BASE64_NEW`
   - Updates `tenants.dek_wrapped`
3. Deploy with `KEK_BASE64=KEK_BASE64_NEW`.
4. Remove `KEK_BASE64_OLD` after 24h grace period.

Until Phase 11 lands, **treat the KEK as effectively unrotatable**. Store it in cold storage (paper or Bitwarden with 2FA).

## Emergency: KEK compromised

If the KEK is confirmed compromised:

1. Announce a brief maintenance window.
2. Follow the KEK rotation above.
3. Force-expire all sessions (bump `DEV_JWT_SECRET` too if in dev mode).
4. Notify affected tenants via a `security` channel Slack.
