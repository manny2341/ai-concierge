# Runbook — GDPR Data Subject Request

A guest emails asking for their data (or asks us to delete it).

## Export

The workspace **owner** hits `/api/v1/gdpr/export` from the API (a dashboard button ships in Phase 11).

```bash
curl -X POST https://api.your-domain.com/api/v1/gdpr/export \
  -H "Authorization: Bearer <owner-jwt>" \
  -H "Content-Type: application/json" \
  -d '{"email":"subject@example.com"}' \
  > subject-export.json
```

Response is a full JSON of: guest row (decrypted email + phone), all conversations they were part of, all messages, all viewing requests. Send this JSON to the guest via secure channel (encrypted email or a signed download link). Retain a receipt for 6 years per UK GDPR.

## Delete

```bash
curl -X POST https://api.your-domain.com/api/v1/gdpr/delete \
  -H "Authorization: Bearer <owner-jwt>" \
  -H "Content-Type: application/json" \
  -d '{"email":"subject@example.com"}'
```

Cascade deletes:
- `viewing_requests` where `guest_id` matches
- `recommendations` linked via conversations
- `conversations` (cascades to `messages`)
- `guests` row itself

`audit_log` retains a record of the deletion action (`gdpr.delete` with the email hash), NOT the plaintext email. This is legally required for defensibility.

## Verification

Re-run the export — should return `records: []`.

## Response SLA

- Acknowledge within 72h.
- Fulfil within 30 days (UK GDPR Art. 12).
