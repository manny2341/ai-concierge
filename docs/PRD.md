# Product Requirements Document — AI Concierge Property Assistant

**Version:** 0.1 (MVP)
**Owner:** Steady Manny
**Status:** Draft — Phase 1
**Last Updated:** 2026-07-15

---

## 1. Vision

An AI-powered concierge platform that lets property businesses (hotels, student accommodations, estate agents, PMCs) deploy a branded assistant which understands their inventory, converses with prospects, recommends the best-fit room, answers policy questions, and books viewings — replacing form-based lead capture with a chat that closes.

## 2. Problem

Property businesses lose bookings at three points:
1. **Slow first response.** Enquiries arrive at 11pm; staff reply at 9am the next day. Prospect has already contacted a competitor.
2. **Wrong recommendations.** Staff push whatever room is empty rather than the room the prospect actually wants. Low conversion, high cancellation.
3. **Manual scheduling.** Back-and-forth to arrange a viewing kills momentum.

## 3. Target Customers

**Primary (MVP):** UK student accommodation providers with 50–500 rooms across 1–5 properties.
**Secondary (Post-MVP):** Boutique hotels (10–100 rooms), residential letting agents, serviced apartments.

Chosen because student accommodation has: structured inventory, high volume of similar enquiries, clear seasonality (drives urgency), and price-sensitive prospects who benefit from personalised match rather than "browse all."

## 4. User Roles

| Role | Description | Primary Goals |
|---|---|---|
| **Property Owner / Admin** | Business owner or head of ops. Owns billing, tenant account. | Configure the assistant, onboard properties, view analytics, manage staff. |
| **Property Manager** | Day-to-day operator. | Update inventory, review AI conversations, confirm viewings, correct AI mistakes. |
| **Guest / Tenant (Prospect)** | End user looking for a room. | Get a room recommendation, ask questions, book a viewing — without filling forms. |
| **AI Concierge System** | The assistant itself. | Understand the prospect, retrieve accurate inventory + policy info, recommend rooms, escalate when unsure. |

## 5. MVP Scope

### 5.1 In Scope (v0.1)

**Guest-facing chat**
- Embeddable web chat widget + hosted chat page.
- Natural-language conversation to elicit preferences (property type, room type, budget, location, move-in date, duration, occupants, facilities).
- Property + room recommendation with match score and reasoning.
- FAQ answering grounded in property's uploaded documents (RAG).
- Viewing request capture (date/time preference → notification to manager).

**Admin dashboard**
- Auth (email + password, magic link).
- Multi-tenant workspace per business.
- Property + room CRUD (name, location, description, price, availability, facilities, images).
- Document upload for AI knowledge base (PDF, DOCX, TXT) with re-indexing.
- Conversation transcripts + AI recommendations viewer.
- Viewing requests inbox with confirm/decline.
- Analytics: enquiries, conversion (enquiry → viewing → booked), top-requested facilities, popular rooms.

**AI system**
- Claude Sonnet 4.6 for conversation; Claude Haiku 4.5 for classification + scoring.
- RAG over property documents using pgvector + `text-embedding-3-small` (OpenAI) or Voyage embeddings.
- Recommendation engine with weighted scoring (budget, room type, facilities, location, availability, lifestyle).
- Conversation memory persisted per session.

### 5.2 Out of Scope (v0.1)

Explicitly deferred to keep MVP shippable:
- Payments / actual booking (only viewing scheduling).
- WhatsApp, SMS, voice channels (Phase 10).
- Mobile apps (web only).
- Multi-language (English only).
- Virtual tours / computer vision.
- Smart pricing.
- Third-party PMS/CRM integrations.
- White-label / custom domain per tenant.

## 6. User Stories

### 6.1 Property Owner
- As an owner, I sign up, verify email, and create my workspace so I can start onboarding properties within 10 minutes.
- As an owner, I invite a manager with a role so they can update inventory without seeing billing.
- As an owner, I view a weekly analytics email so I know if the assistant is producing bookings.

### 6.2 Property Manager
- As a manager, I add a property with rooms, prices, and facilities so the AI knows what's available.
- As a manager, I upload our house rules PDF so the AI can answer policy questions accurately.
- As a manager, I see all AI conversations from the last 24h so I can spot mistakes.
- As a manager, I mark an AI response as "wrong" so it feeds back into evaluation.
- As a manager, I confirm a viewing request so the prospect gets a calendar invite.

### 6.3 Guest / Prospect
- As a prospect, I open the chat and describe what I want in plain English so I don't fill a form.
- As a prospect, I see 1–3 recommended rooms with a match score and reasoning so I trust the suggestion.
- As a prospect, I ask "does it have a study desk?" and get a grounded answer so I don't have to email.
- As a prospect, I request a viewing at a time that works for me so I don't wait for a callback.

## 7. Success Metrics

**North-star metric:** Enquiry → confirmed viewing conversion rate.

**Product KPIs (target after 90 days of live pilot):**
- ≥ 40% of chats produce a recommendation the user engages with (clicks / requests viewing).
- ≥ 25% enquiry → viewing conversion (vs. ~10% form baseline).
- ≥ 90% AI answer groundedness (manager-rated sample of 100 responses).
- ≤ 5% hallucination rate on policy questions.
- < 3s median time-to-first-token.

**Business KPIs:**
- 3 paying pilot customers within 60 days of MVP launch.
- Net Revenue Retention > 100% at month 6.

## 8. Assumptions

- Property businesses will provide structured inventory data (via dashboard input; no PMS integration in v0.1).
- Prospects will engage with a chat interface (validated by widespread adoption of Intercom-style widgets).
- LLM API costs at MVP scale (< 10k conversations/mo) are < £500/mo per tenant.
- GDPR compliance is required from day 1 (UK/EU customer base).

## 9. Constraints

- **Regulatory:** GDPR (data subject rights, consent, retention), UK Data Protection Act.
- **Cost:** Per-tenant LLM spend must be capped and observable.
- **Trust:** AI must never invent room details or prices. Groundedness > fluency.
- **Latency:** First token in < 3s for good chat UX.

## 10. Open Questions

1. Do we allow guests to chat anonymously, or require email upfront? *Recommendation: anonymous chat, capture email only at viewing request.*
2. Do we let tenants customise the AI persona/tone? *Recommendation: v0.2 — MVP ships one professional tone.*
3. Do we support multiple currencies at MVP? *Recommendation: GBP only for MVP; multi-currency in v0.2.*
4. How long do we retain conversation transcripts? *Proposal: 90 days default, tenant-configurable, hard delete on request.*

## 11. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| LLM hallucinates room details | Loss of trust, legal exposure | Strict RAG grounding, refusal to answer when confidence low, human escalation |
| Cost overrun from long conversations | Margin erosion | Per-tenant token budgets, conversation length limits, cheap model for classification |
| Poor recommendations at cold start | Pilot churn | Manual scoring weights tunable per tenant; fallback to "here are all rooms matching hard filters" |
| GDPR breach | Fines, reputational damage | Encrypted PII, DPA with subprocessors, DSR endpoints from day 1 |
