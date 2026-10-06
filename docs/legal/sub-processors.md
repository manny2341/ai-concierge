# Sub-processors

**Draft — requires review. Verify every row against the deployment before
sharing with a tenant.**

A DPA has to list these, and a controller has to be told before one changes.
Derived from the providers the code actually calls; cross-check against the
Railway and Vercel environment variables that are set in production, since an
unset key means that provider is *not* in use (the app falls back to a local
implementation).

| Sub-processor | Purpose | Guest personal data? | Where |
|---|---|---|---|
| **Anthropic** | Generates assistant replies and extracts stated preferences | **Yes** — the text a guest types is sent, which may contain anything they chose to include | US / EU |
| **OpenAI** | Embeds uploaded property documents for retrieval | No guest data. Tenant documents only. | US |
| **Railway** | Application hosting, Postgres, Redis | **Yes** — the primary data store | [REGION] |
| **Cloudflare (R2)** | Stores property images and documents | No guest data | [REGION] |
| **Supabase** | Authentication for tenant staff accounts | No guest data. Staff only. | [REGION] |
| **Resend** | Sends viewing-request and confirmation emails | **Yes** — guest name, email, requested time | US / EU |
| **Vercel** | Hosts the frontend and the chat widget | Transits guest input; does not store it | Global edge |
| **Sentry** | Error reporting | Should not, but see the warning below | [REGION] |

## Sentry is the one to watch

Error reports can carry request bodies, and a chat request body *is* guest
input. Before enabling Sentry in production, confirm that request bodies and
message content are scrubbed, or it becomes an undisclosed processor of guest
personal data. This has not been verified.

## Not sub-processors

- **The Odds API, ESPN** — unrelated to this product. Listed here only because
  they appear in other projects in the same account and should not be copied in
  by mistake.

## When this list changes

A controller must be told in advance of a new or replaced sub-processor, with an
opportunity to object. Changing an LLM provider is a sub-processor change, not
an implementation detail — swapping Anthropic for another vendor requires
notice, even though nothing in the product's behaviour visibly changes.
