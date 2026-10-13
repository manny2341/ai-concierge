import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch } from "./api";

/** Build a Response-like stub without pulling in a DOM. */
function reply(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => {
      if (body === undefined) throw new Error("no body");
      return body;
    },
  } as Response;
}

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

/** Await a rejection and narrow it, so assertions aren't made on `unknown`. */
async function caughtApiError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (e) {
    if (e instanceof ApiError) return e;
    throw e;
  }
  throw new Error("expected the request to reject with an ApiError");
}

function lastCall() {
  const [url, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit];
  return { url, init, headers: new Headers(init.headers) };
}

describe("apiFetch", () => {
  it("prefixes the path with the configured backend URL and API version", async () => {
    fetchMock.mockResolvedValue(reply(200, { ok: true }));
    await apiFetch("/health/live");
    const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8080";
    expect(lastCall().url).toBe(`${backendUrl}/api/v1/health/live`);
  });

  it("never caches — stale tenant data would leak across requests", async () => {
    fetchMock.mockResolvedValue(reply(200, {}));
    await apiFetch("/x");
    expect(lastCall().init.cache).toBe("no-store");
  });

  it("infers Content-Type only when there is a body", async () => {
    fetchMock.mockResolvedValue(reply(200, {}));

    await apiFetch("/x", { method: "POST", body: JSON.stringify({ a: 1 }) });
    expect(lastCall().headers.get("Content-Type")).toBe("application/json");

    await apiFetch("/x");
    expect(lastCall().headers.get("Content-Type")).toBeNull();
  });

  it("does not override a caller-supplied Content-Type", async () => {
    fetchMock.mockResolvedValue(reply(200, {}));
    await apiFetch("/x", {
      method: "POST",
      body: "a=1",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    expect(lastCall().headers.get("Content-Type")).toBe("application/x-www-form-urlencoded");
  });

  it("attaches the bearer token and tenant slug when given", async () => {
    fetchMock.mockResolvedValue(reply(200, {}));
    await apiFetch("/x", { token: "tok123", tenantSlug: "acme-rooms" });
    const { headers } = lastCall();
    expect(headers.get("Authorization")).toBe("Bearer tok123");
    expect(headers.get("X-Tenant-Slug")).toBe("acme-rooms");
  });

  it("omits auth headers when not given", async () => {
    fetchMock.mockResolvedValue(reply(200, {}));
    await apiFetch("/x");
    const { headers } = lastCall();
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("X-Tenant-Slug")).toBeNull();
  });

  it("returns null for 204 without reading a body", async () => {
    const json = vi.fn();
    fetchMock.mockResolvedValue({ ok: true, status: 204, json } as unknown as Response);
    await expect(apiFetch("/x", { method: "DELETE" })).resolves.toBeNull();
    expect(json).not.toHaveBeenCalled();
  });

  it("raises ApiError carrying the backend's detail message", async () => {
    fetchMock.mockResolvedValue(reply(403, { detail: "role 'viewer' not allowed" }));
    const err = await caughtApiError(apiFetch("/x"));
    expect(err.status).toBe(403);
    expect(err.message).toBe("role 'viewer' not allowed");
    expect(err.payload).toEqual({ detail: "role 'viewer' not allowed" });
  });

  it("falls back to the status code when the error body has no detail", async () => {
    fetchMock.mockResolvedValue(reply(500, { oops: true }));
    await expect(apiFetch("/x")).rejects.toThrow("API 500");
  });

  it("falls back to the status code when the error body is unparseable", async () => {
    fetchMock.mockResolvedValue(reply(502, undefined));
    const err = await caughtApiError(apiFetch("/x"));
    expect(err.message).toBe("API 502");
    expect(err.payload).toBeNull();
  });
});
