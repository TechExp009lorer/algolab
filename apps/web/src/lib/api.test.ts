import { describe, expect, it } from "vitest";

import { api, ApiError, buildUrl } from "@/lib/api";
import { mockApi } from "@/test/utils";

describe("api client", () => {
  it("builds query strings, skipping empty values and repeating arrays", () => {
    expect(buildUrl("/backtests", { page: 2, q: "", status: undefined, ids: ["a", "b"] })).toBe("/api/v1/backtests?page=2&ids=a&ids=b");
  });

  it("sends the CSRF cookie value on state-changing requests only", async () => {
    document.cookie = "algolab_csrf=token-123; path=/";
    const { calls } = mockApi([
      { method: "POST", match: /\/backtests$/, body: { id: "x", status: "queued" } },
      { method: "GET", match: /\/backtests$/, body: { items: [] } },
    ]);
    await api("/backtests", { method: "POST", body: { a: 1 } });
    await api("/backtests");
    expect(calls[0].headers["X-CSRF-Token"]).toBe("token-123");
    expect(calls[0].headers["Content-Type"]).toBe("application/json");
    expect(calls[0].body).toEqual({ a: 1 });
    expect(calls[1].headers["X-CSRF-Token"]).toBeUndefined();
  });

  it("turns structured API errors into ApiError with field errors", async () => {
    mockApi([
      {
        method: "POST",
        match: /\/auth\/register$/,
        status: 422,
        body: {
          error: { code: "validation_error", message: "password too short", details: [{ loc: ["body", "password"], msg: "password too short" }] },
          request_id: "req-1",
        },
      },
    ]);
    const error = await api("/auth/register", { method: "POST", body: {} }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    expect(apiError.status).toBe(422);
    expect(apiError.code).toBe("validation_error");
    expect(apiError.requestId).toBe("req-1");
    expect(apiError.fieldErrors()).toEqual({ password: "password too short" });
  });
});
