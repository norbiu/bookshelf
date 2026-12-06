import { afterEach, describe, expect, it, vi } from "vitest";
import { mockFetch } from "../test/utils";
import { api, ApiError, buildQuery, setCsrfToken, setUnauthorizedHandler } from "./client";

afterEach(() => {
  setCsrfToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("sends the CSRF token on state-changing requests only", async () => {
    const fetchMock = mockFetch({ body: {} });
    setCsrfToken("tok");
    await api("/books");
    await api("/books", { method: "POST", body: { title: "X" } });
    const getHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Record<string, string>;
    const postHeaders = fetchMock.mock.calls[1]?.[1]?.headers as Record<string, string>;
    expect(getHeaders["X-CSRF-Token"]).toBeUndefined();
    expect(postHeaders["X-CSRF-Token"]).toBe("tok");
  });

  it("turns the error envelope into an ApiError", async () => {
    mockFetch({
      status: 409,
      body: { error: { code: "duplicate_isbn", message: "Există deja.", details: { book_id: "b1" } } },
    });
    const error = await api("/books", { method: "POST", body: {} }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, code: "duplicate_isbn", message: "Există deja." });
    expect((error as ApiError).details.book_id).toBe("b1");
  });

  it("reports a network failure in Romanian", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await expect(api("/books")).rejects.toMatchObject({ code: "network_error" });
  });

  it("calls the unauthorized handler on 401", async () => {
    mockFetch({ status: 401, body: { error: { code: "not_authenticated", message: "x" } } });
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    await api("/books").catch(() => undefined);
    expect(handler).toHaveBeenCalled();
  });

  it("builds query strings without empty values", () => {
    expect(buildQuery({ a: 1, b: undefined, c: "", d: false, e: null })).toBe("?a=1&d=false");
    expect(buildQuery({})).toBe("");
  });
});
