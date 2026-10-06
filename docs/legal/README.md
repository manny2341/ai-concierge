# Legal documents

**Status: drafts. Not reviewed by a solicitor. Do not publish as-is.**

These were written from the system's actual behaviour — the fields it collects,
the providers it sends data to, the retention windows it now enforces — so a
reviewer starts from something accurate rather than a template. That is the
point of them. It is not legal advice, and whoever reviews them should assume
every factual claim needs checking against the deployment as shipped.

| Document | Audience | Purpose |
|---|---|---|
| [`privacy-policy.md`](privacy-policy.md) | Guests | What is collected in the chat, why, who sees it, how long it is kept |
| [`terms-of-service.md`](terms-of-service.md) | Tenants (hotels, landlords, agents) | The commercial and acceptable-use terms |
| [`dpa.md`](dpa.md) | Tenants | Data processing agreement. **You are the processor; the tenant is the controller.** |
| [`sub-processors.md`](sub-processors.md) | Tenants | The list a DPA has to reference |
| [`retention.md`](retention.md) | Internal + tenants | What is deleted when, and what the code actually does |

## Before a pilot

- [ ] Solicitor review, with UK GDPR and the EU AI Act transparency duty in scope.
- [ ] Fill every `[SQUARE BRACKET]` placeholder — company name, registration
      number, registered address, contact addresses.
- [ ] Decide whether an EU representative or a UK representative is required,
      based on where tenants and guests are.
- [ ] Sign a DPA with the pilot tenant **before** any real guest data is
      processed. Processing a controller's personal data without one is itself a
      compliance gap, separate from anything in the policies.
- [ ] Publish the privacy policy at a stable URL and set `PRIVACY_POLICY_URL`
      so the chat widget links to it.
- [ ] Complete a DPIA. Automated recommendations about housing, applied to
      people's living arrangements, is the kind of processing that invites one.

## What the code already does

Claims in these documents that are implemented rather than aspirational:

- Guest email and phone are encrypted at rest with a per-tenant key
  (`app/services/crypto.py`); email is additionally hashed so a guest can be
  found again without decrypting.
- Conversations and messages are hard-deleted after 90 days by default,
  configurable per tenant (`app/services/retention.py`, nightly).
- Export and erasure endpoints exist (`/api/v1/gdpr/export`, `/gdpr/delete`)
  with a runbook at [`../runbooks/gdpr-dsr.md`](../runbooks/gdpr-dsr.md).
- Tenant data is isolated by Postgres row-level security, not by application
  filtering.
- The chat UI discloses that the assistant is an AI and that messages are
  shared with the property's staff.
