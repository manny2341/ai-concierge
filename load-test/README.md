# Load tests

k6 scripts for pre-launch sanity checks.

## Run locally

```bash
# Install k6 (macOS)
brew install k6

# Boot the stack first
docker compose up -d

# Then, from the repo root:
k6 run load-test/chat.js
```

## Run against production

⚠️ **Never** run these against your own prod without a heads-up to your provider — Anthropic/OpenAI will 429 you and you'll burn LLM budget.

Use the staging URL if you have one:

```bash
BASE_URL=https://api.staging.your-domain.com TENANT_SLUG=steady-manor k6 run load-test/chat.js
```

## Scripts

- [`chat.js`](chat.js) — 100 concurrent chat sessions, 8 turns each. Asserts p95 first-token latency < 3s and error rate < 1%.
