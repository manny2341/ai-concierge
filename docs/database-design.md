# Database Design — AI Concierge Property Assistant

**Version:** 0.1 (MVP)
**Engine:** PostgreSQL 16 + extensions: `pgvector`, `pg_trgm`, `uuid-ossp`, `citext`
**Migration tool:** Alembic
**Last Updated:** 2026-07-15

---

## 1. Design Principles

1. **Multi-tenant by default.** Every business table carries `tenant_id`. Postgres RLS policies enforce isolation.
2. **UUIDv7 primary keys.** Time-ordered UUIDs for index locality without exposing counts.
3. **Soft delete via `deleted_at`.** Rooms, properties, documents — never hard delete (analytics + audit).
4. **Timestamps everywhere.** `created_at`, `updated_at` on every table; triggers keep `updated_at` current.
5. **PII segregation.** Guest emails/phones live in `guests` table with column-level encryption; conversations reference `guest_id`.
6. **Embeddings colocated.** `document_chunks.embedding` uses `vector(1536)` (pgvector) with an `ivfflat` index.

## 2. Entity–Relationship Overview

```
tenants ─┬─< users_tenants >─ users
         │
         ├─< properties ─┬─< rooms ─< room_facilities >─ facilities
         │               │
         │               └─< documents ─< document_chunks (embeddings)
         │
         ├─< tenant_scoring_config
         │
         ├─< conversations ─┬─< messages
         │                  ├─< recommendations ─── rooms
         │                  └─── guests
         │
         ├─< viewing_requests ── rooms, guests, conversations
         │
         └─< audit_log
```

## 3. Tables

### 3.1 `tenants` — Business accounts

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK | UUIDv7 |
| `slug` | `citext` UNIQUE NOT NULL | For public chat URL (`/c/{slug}`) |
| `name` | `text` NOT NULL |  |
| `plan` | `text` NOT NULL DEFAULT `'trial'` | `trial`, `starter`, `growth`, `enterprise` |
| `settings` | `jsonb` NOT NULL DEFAULT `'{}'` | Widget colours, opening hours, timezone |
| `created_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| `updated_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| `deleted_at` | `timestamptz` |  |

### 3.2 `users` — Human accounts (across all tenants)

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `email` | `citext` UNIQUE NOT NULL |  |
| `full_name` | `text` |  |
| `supabase_user_id` | `uuid` UNIQUE | If using Supabase Auth |
| `created_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| `updated_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |

### 3.3 `users_tenants` — Membership + role

| Column | Type | Notes |
|---|---|---|
| `user_id` | `uuid` FK → `users.id` ON DELETE CASCADE |  |
| `tenant_id` | `uuid` FK → `tenants.id` ON DELETE CASCADE |  |
| `role` | `text` NOT NULL | `owner`, `manager`, `viewer` |
| `invited_by` | `uuid` FK → `users.id` |  |
| `joined_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| PRIMARY KEY | `(user_id, tenant_id)` |  |

### 3.4 `properties`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` FK → `tenants.id` NOT NULL |  |
| `name` | `text` NOT NULL |  |
| `type` | `text` NOT NULL | `student`, `hotel`, `serviced_apt`, `residential` |
| `address_line1` | `text` |  |
| `address_line2` | `text` |  |
| `city` | `text` |  |
| `postcode` | `text` |  |
| `country` | `text` NOT NULL DEFAULT `'GB'` |  |
| `latitude` | `numeric(9,6)` |  |
| `longitude` | `numeric(9,6)` |  |
| `description` | `text` |  |
| `hero_image_url` | `text` |  |
| `metadata` | `jsonb` NOT NULL DEFAULT `'{}'` | Opening times, contact email, etc. |
| `created_at` / `updated_at` / `deleted_at` |  |  |

Indexes: `(tenant_id)`, `(tenant_id, city)`, GIN on `metadata`.

### 3.5 `rooms`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL | Denormalised for RLS + query speed |
| `property_id` | `uuid` FK → `properties.id` NOT NULL |  |
| `name` | `text` NOT NULL | e.g. "Room 204" |
| `room_type` | `text` NOT NULL | `single`, `double`, `studio`, `en_suite`, `shared`, `1_bed`, `2_bed` |
| `price_amount` | `numeric(10,2)` NOT NULL |  |
| `price_currency` | `text` NOT NULL DEFAULT `'GBP'` |  |
| `price_period` | `text` NOT NULL | `week`, `month`, `night` |
| `available_from` | `date` |  |
| `available_until` | `date` |  |
| `is_available` | `boolean` NOT NULL DEFAULT `true` |  |
| `size_sqm` | `numeric(5,1)` |  |
| `floor` | `int` |  |
| `description` | `text` |  |
| `images` | `text[]` NOT NULL DEFAULT `'{}'` | Array of R2 URLs |
| `metadata` | `jsonb` NOT NULL DEFAULT `'{}'` |  |
| `created_at` / `updated_at` / `deleted_at` |  |  |

Indexes: `(tenant_id, property_id)`, `(tenant_id, is_available, price_amount)`, GIN on `metadata`.

### 3.6 `facilities` — Global + tenant-custom catalog

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NULL | NULL = global catalog entry |
| `key` | `text` NOT NULL | `gym`, `study_area`, `cinema`, `dining`, `wifi`, `parking`, `en_suite`, `pet_friendly` |
| `label` | `text` NOT NULL |  |
| `category` | `text` | `wellness`, `study`, `social`, `basics` |
| `icon` | `text` |  |
| UNIQUE | `(tenant_id, key)` NULLS NOT DISTINCT |  |

Seed on install: ~40 common facility keys.

### 3.7 `room_facilities` — Many-to-many

| Column | Type | Notes |
|---|---|---|
| `room_id` | `uuid` FK → `rooms.id` ON DELETE CASCADE |  |
| `facility_id` | `uuid` FK → `facilities.id` ON DELETE CASCADE |  |
| `tenant_id` | `uuid` NOT NULL |  |
| PRIMARY KEY | `(room_id, facility_id)` |  |

### 3.8 `documents` — Uploaded knowledge base files

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `property_id` | `uuid` FK → `properties.id` NULL | NULL = tenant-wide |
| `title` | `text` NOT NULL |  |
| `source_url` | `text` NOT NULL | R2 URL |
| `mime_type` | `text` NOT NULL |  |
| `byte_size` | `bigint` NOT NULL |  |
| `status` | `text` NOT NULL DEFAULT `'pending'` | `pending`, `processing`, `ready`, `failed` |
| `uploaded_by` | `uuid` FK → `users.id` |  |
| `metadata` | `jsonb` NOT NULL DEFAULT `'{}'` |  |
| `created_at` / `updated_at` / `deleted_at` |  |  |

### 3.9 `document_chunks` — Vector index

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `document_id` | `uuid` FK → `documents.id` ON DELETE CASCADE NOT NULL |  |
| `chunk_index` | `int` NOT NULL |  |
| `content` | `text` NOT NULL |  |
| `token_count` | `int` NOT NULL |  |
| `embedding` | `vector(1536)` NOT NULL |  |
| `metadata` | `jsonb` NOT NULL DEFAULT `'{}'` | Page number, section heading |
| `created_at` |  |  |

Indexes: `ivfflat` on `embedding` with `vector_cosine_ops`, lists=100; `(tenant_id, document_id)`.

### 3.10 `tenant_scoring_config`

| Column | Type | Notes |
|---|---|---|
| `tenant_id` | `uuid` PK FK → `tenants.id` |  |
| `weights` | `jsonb` NOT NULL | `{ "budget": 0.30, "room_type": 0.20, ... }` |
| `updated_at` |  |  |

### 3.11 `guests` — Prospect PII (encrypted)

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `email_encrypted` | `bytea` | AES-GCM |
| `email_hash` | `bytea` | For lookup (HMAC-SHA256) |
| `phone_encrypted` | `bytea` |  |
| `name` | `text` |  |
| `consent_at` | `timestamptz` |  |
| `created_at` |  |  |

Index: `(tenant_id, email_hash)`.

### 3.12 `conversations`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `guest_id` | `uuid` FK → `guests.id` NULL | NULL until email captured |
| `session_token` | `text` UNIQUE NOT NULL | Rotates on each new session |
| `channel` | `text` NOT NULL DEFAULT `'web'` | `web`, `whatsapp` (future) |
| `status` | `text` NOT NULL DEFAULT `'active'` | `active`, `closed`, `escalated` |
| `preferences` | `jsonb` NOT NULL DEFAULT `'{}'` | Extracted structured prefs (budget, dates, facilities...) |
| `summary` | `text` | LLM-generated on close |
| `started_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| `ended_at` | `timestamptz` |  |
| `metadata` | `jsonb` NOT NULL DEFAULT `'{}'` |  |

Indexes: `(tenant_id, started_at DESC)`, `(tenant_id, status)`.

### 3.13 `messages`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `conversation_id` | `uuid` FK → `conversations.id` ON DELETE CASCADE NOT NULL |  |
| `role` | `text` NOT NULL | `user`, `assistant`, `system`, `tool` |
| `content` | `text` NOT NULL |  |
| `tool_calls` | `jsonb` |  |
| `tokens_in` | `int` |  |
| `tokens_out` | `int` |  |
| `model` | `text` | `claude-sonnet-4-6`, `claude-haiku-4-5-20251001` |
| `retrieved_chunks` | `uuid[]` | For groundedness audit |
| `manager_feedback` | `text` | `good`, `bad`, `hallucination` |
| `created_at` |  |  |

Indexes: `(conversation_id, created_at)`.

### 3.14 `recommendations`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `conversation_id` | `uuid` FK → `conversations.id` NOT NULL |  |
| `room_id` | `uuid` FK → `rooms.id` NOT NULL |  |
| `score` | `numeric(5,2)` NOT NULL | 0–100 |
| `score_breakdown` | `jsonb` NOT NULL | Sub-scores |
| `reasoning` | `text` | LLM-generated summary |
| `presented_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |
| `clicked_at` | `timestamptz` |  |

Indexes: `(conversation_id, score DESC)`, `(tenant_id, room_id, presented_at)`.

### 3.15 `viewing_requests`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `conversation_id` | `uuid` FK → `conversations.id` |  |
| `room_id` | `uuid` FK → `rooms.id` NOT NULL |  |
| `guest_id` | `uuid` FK → `guests.id` NOT NULL |  |
| `preferred_datetime` | `timestamptz` NOT NULL |  |
| `alternate_datetime` | `timestamptz` |  |
| `status` | `text` NOT NULL DEFAULT `'pending'` | `pending`, `confirmed`, `declined`, `completed`, `no_show`, `cancelled` |
| `notes` | `text` |  |
| `confirmed_by` | `uuid` FK → `users.id` |  |
| `confirmed_at` | `timestamptz` |  |
| `created_at` / `updated_at` |  |  |

Indexes: `(tenant_id, status, preferred_datetime)`.

### 3.16 `audit_log`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` PK |  |
| `tenant_id` | `uuid` NOT NULL |  |
| `actor_user_id` | `uuid` FK → `users.id` |  |
| `action` | `text` NOT NULL | `property.create`, `room.delete`, `viewing.confirm`, ... |
| `entity_type` | `text` NOT NULL |  |
| `entity_id` | `uuid` |  |
| `diff` | `jsonb` |  |
| `ip_address` | `inet` |  |
| `user_agent` | `text` |  |
| `created_at` | `timestamptz` NOT NULL DEFAULT `now()` |  |

Partitioned by month.

## 4. Row-Level Security

Enabled on all tenant tables. Policy template:

```sql
ALTER TABLE properties ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON properties
  USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
```

Middleware sets `app.current_tenant_id` at the start of every request (via `SET LOCAL`), rolled back on connection release.

## 5. Indexes Summary

- All FKs indexed.
- Composite `(tenant_id, <hot_column>)` on every business table.
- GIN on `jsonb` `metadata` columns where filtered.
- `ivfflat` on `document_chunks.embedding`.
- `pg_trgm` on `rooms.name`, `properties.name`, `properties.city` for dashboard search.

## 6. Seed Data

- `facilities` catalog (~40 global entries).
- Demo tenant: `steady-manor` with 2 properties, 12 rooms, 1 uploaded policy PDF.
- Never seed guest data with real names — use "Steady Manny" alias per user preference.

## 7. Retention & Deletion

- `conversations` + `messages`: hard delete after 90 days (configurable per tenant).
- `guests`: DSR endpoint hard-deletes; email_hash retained as tombstone.
- `audit_log`: 2 year retention, then archive to R2.

## 8. Migrations

Alembic. Migration checklist:
- Always additive first (add column nullable, backfill, then set NOT NULL).
- Never `DROP` in a migration that ships with app code that references the column.
- Zero-downtime rule: two deploys for column removal.
