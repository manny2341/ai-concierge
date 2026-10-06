# Data Processing Agreement (template)

**DRAFT. Not reviewed by a solicitor. This is a starting point for one to
review, not a document to sign.**

Between **[COMPANY NAME]** ("Processor") and **[TENANT NAME]** ("Controller").

The direction matters and is easy to get backwards: the tenant decides what
happens to guest data, so the **tenant is the controller and we are the
processor**. Everything below follows from that.

---

## 1. Subject matter

The Processor supplies an AI concierge assistant that answers guest enquiries,
suggests rooms and relays viewing requests. In doing so it processes personal
data of the Controller's prospective guests on the Controller's behalf.

## 2. Duration

For as long as the Controller holds an active subscription, plus the deletion
period in clause 9.

## 3. Nature and purpose

| | |
|---|---|
| **Categories of data subject** | Prospective guests, tenants and residents who use the chat |
| **Categories of personal data** | Chat message content; stated preferences (budget, room type, area, dates, occupancy, facilities, lifestyle); name; email address; telephone number; requested viewing times; free-text notes |
| **Special category data** | None requested. **Guests type freely, so health or other special-category data may be volunteered unprompted.** Neither party solicits it; the Controller should instruct staff not to act on it. See clause 11. |
| **Processing operations** | Collection, storage, retrieval, generation of replies via an LLM, automated ranking of rooms, email notification, export and erasure on request, deletion on expiry |

## 4. Controller's instructions

The Processor processes personal data only on the Controller's documented
instructions, which comprise this agreement, the subscription terms, and the
Controller's own configuration of the service (retention window, scoring
weights, staff access).

The Processor informs the Controller if an instruction appears to infringe data
protection law.

## 5. Confidentiality

Personnel with access are bound by confidentiality and are granted access only
as needed. [STATE WHO HAS PRODUCTION ACCESS. For a solo operator this is one
named person, and saying so plainly is better than implying a team.]

## 6. Security

Implemented at the time of writing:

- Guest email addresses and telephone numbers are encrypted at rest using a key
  unique to the Controller's workspace.
- Tenant isolation is enforced by Postgres row-level security, so a query on
  behalf of one tenant cannot return another's rows.
- Transport is encrypted (TLS).
- Authentication for staff accounts is delegated to an identity provider; roles
  limit what each member of staff can do.
- Access to the production database is restricted to [WHO].
- An audit log records staff mutations and is retained for two years.

Not yet implemented, and to be removed from this list only once true:

- [ ] Penetration test.
- [ ] Formal backup *restore* test. Backups that have never been restored are
      not yet backups.
- [ ] Documented access review.

## 7. Sub-processors

The Controller authorises the sub-processors listed in
[`sub-processors.md`](sub-processors.md). The Processor gives at least **30 days'**
notice before adding or replacing one, during which the Controller may object on
reasonable data protection grounds; if the objection cannot be resolved, the
Controller may terminate the affected service.

Changing the LLM provider is a sub-processor change requiring notice, even
though the product's behaviour does not visibly alter.

## 8. Data subject rights

The Processor assists the Controller in responding to requests, and provides:

- **Export** — machine-readable copy of a guest's data (`/api/v1/gdpr/export`).
- **Erasure** — permanent deletion (`/api/v1/gdpr/delete`).

If a request reaches the Processor directly, it is forwarded to the Controller
and not acted upon without the Controller's instruction.

## 9. Deletion

Conversations and messages are hard-deleted after the Controller's configured
retention window, 90 days by default, enforced nightly.

On termination, the Processor deletes the Controller's personal data within
**[30] days**, except where law requires retention. Written confirmation on
request.

## 10. Breach notification

The Processor notifies the Controller **without undue delay and in any event
within 24 hours** of becoming aware of a personal data breach, with the nature
of the breach, the categories and approximate number of data subjects affected,
likely consequences and remedial steps.

The Controller is responsible for notifying the supervisory authority and data
subjects where required.

## 11. Automated processing and AI

The assistant generates replies with a large language model and ranks rooms
algorithmically. The Controller acknowledges:

- Generated replies **can be factually wrong.** The chat discloses this to
  guests. The Controller is responsible for the accuracy of the property
  information it uploads, which is what the assistant answers from.
- Room suggestions are suggestions. A member of the Controller's staff makes
  any decision affecting a guest. The Controller must not configure the service,
  or instruct staff, so that an offer of accommodation is decided solely by the
  software — that engages the automated decision-making provisions of UK GDPR
  Article 22.
- Guests may volunteer special-category data in free text. The Controller
  instructs its staff not to use it as a basis for any decision.

## 12. Audit

On reasonable notice and no more than once a year, the Processor provides
information necessary to demonstrate compliance, and submits to audit. Where
available, a third-party report may be provided instead.

## 13. International transfers

Where a sub-processor processes data outside the UK, transfers rely on
[MECHANISM]. Details per provider in [`sub-processors.md`](sub-processors.md).

## 14. Liability

As set out in the subscription terms. [A SOLICITOR SHOULD SET THE CAP. Do not
sign a pilot agreement with uncapped liability for a data breach.]

---

**Signed**

Controller: ............................ Date: ............

Processor: ............................. Date: ............
