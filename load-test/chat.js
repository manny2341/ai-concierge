// k6 load test — 100 concurrent chat sessions, 8 turns each.
//
// Success criteria (checked with `--summary-trend-stats`):
//   * p95 first-token latency < 3s
//   * error rate < 1%
//   * every VU completes all 8 turns
//
// Usage:
//   BASE_URL=http://localhost:8080 TENANT_SLUG=steady-manor k6 run load-test/chat.js

import http from "k6/http";
import { check, sleep } from "k6";
import { Trend, Rate } from "k6/metrics";

const BASE = __ENV.BASE_URL || "http://localhost:8080";
const SLUG = __ENV.TENANT_SLUG || "steady-manor";

export const options = {
  scenarios: {
    chatters: {
      executor: "constant-vus",
      vus: 100,
      duration: "60s",
    },
  },
  thresholds: {
    "chat_first_token": ["p(95)<3000"],
    "checks": ["rate>0.99"],
  },
};

const firstTokenLatency = new Trend("chat_first_token", true);
const chatErrors = new Rate("chat_errors");

const TURNS = [
  "Hi, I'm looking for a room",
  "My budget is around £900 per month",
  "A studio would be ideal",
  "September",
  "Six months",
  "Just me",
  "Gym and wifi are a must",
  "Somewhere quiet please",
];

export default function () {
  // 1. Open a session.
  const sessionResp = http.post(
    `${BASE}/api/v1/chat/session`,
    JSON.stringify({ tenant_slug: SLUG }),
    { headers: { "Content-Type": "application/json" } },
  );
  const sessionOk = check(sessionResp, {
    "session created (201)": (r) => r.status === 201,
  });
  if (!sessionOk) {
    chatErrors.add(1);
    return;
  }
  const { session_id, session_token } = JSON.parse(sessionResp.body);

  // 2. Fire 8 turns.
  for (const turn of TURNS) {
    const t0 = Date.now();
    const res = http.post(
      `${BASE}/api/v1/chat/${session_id}/message`,
      JSON.stringify({ content: turn }),
      {
        headers: {
          "Content-Type": "application/json",
          "X-Chat-Session-Token": session_token,
        },
        timeout: "20s",
      },
    );
    const ok = check(res, {
      "message accepted": (r) => r.status === 200,
      "assistant_message event present": (r) =>
        typeof r.body === "string" && r.body.includes("assistant_message"),
    });
    if (!ok) {
      chatErrors.add(1);
    } else {
      chatErrors.add(0);
      firstTokenLatency.add(Date.now() - t0);
    }
    sleep(0.5);
  }
}
