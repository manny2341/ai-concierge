# Runbook — LLM provider outage

**Symptom:** Chat replies stop streaming, `chat.*` endpoints return 5xx bursts, Sentry shows `anthropic.APIError` or `openai.APIError`.

## 1. Confirm the outage

- Check status pages: [status.anthropic.com](https://status.anthropic.com) / [status.openai.com](https://status.openai.com)
- Check Sentry: is it a specific error class (429, 5xx, timeout) or hard connection failures?

## 2. Immediate mitigation

If Anthropic is down but OpenAI is up (or vice versa), swap providers via env:

```bash
# On Railway, backend service → Variables:
LLM_PROVIDER=openai            # or anthropic
CHAT_MODEL=gpt-4o              # or claude-sonnet-4-6
CLASSIFIER_MODEL=gpt-4o-mini   # or claude-haiku-4-5-20251001

railway restart --service backend --service worker
```

`get_llm()` picks up the change on next request — no code deploy needed.

If both providers are down, flip a maintenance banner:

```bash
railway run --service backend python -c "
import redis, os
r = redis.from_url(os.environ['REDIS_URL'])
r.set('maintenance:chat', '1', ex=3600)
"
```

(Frontend reads this and shows "The concierge is temporarily unavailable — we'll be back in a few minutes.")

## 3. Monitoring recovery

Watch Sentry for the error class to drop back to zero. Watch p95 chat latency (log dashboard) to return under 4s.

## 4. Post-mortem

- Log the incident window in [`docs/incidents/`](../incidents/)
- Consider adding a real failover chain (Anthropic → OpenAI → maintenance) to `LLMProvider` if this happens more than once/quarter.
