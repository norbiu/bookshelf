import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { vi } from "vitest";
import type { Book } from "../api/types";

export function makeBook(overrides: Partial<Book> = {}): Book {
  return {
    id: "b1",
    title: "Povești",
    subtitle: null,
    isbn13: null,
    publisher: null,
    publication_year: null,
    language: "ro",
    description: null,
    cover_url: null,
    publisher_age_min_months: 36,
    publisher_age_max_months: 72,
    custom_age_min_months: null,
    custom_age_max_months: null,
    age_source_url: null,
    age_source_name: null,
    owned: false,
    has_read: false,
    wishlist_override: null,
    created_at: "2026-01-01T10:00:00Z",
    updated_at: "2026-01-01T10:00:00Z",
    authors: [{ id: "a1", name: "Ion Creangă" }],
    effective_age_min_months: 36,
    effective_age_max_months: 72,
    effective_age_source: "publisher",
    currently_borrowed: false,
    ever_borrowed: false,
    discovery_eligible: true,
    ...overrides,
  };
}

export interface MockResponse {
  status?: number;
  body?: unknown;
}

/** Replaces fetch; each call takes the next response (the last one repeats). */
export function mockFetch(...responses: MockResponse[]) {
  const fn = vi.fn(async (...args: [string, RequestInit?]) => {
    void args;
    const next = responses.length > 1 ? responses.shift()! : responses[0]!;
    const status = next.status ?? 200;
    return new Response(status === 204 ? null : JSON.stringify(next.body ?? {}), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function requestUrl(fn: ReturnType<typeof mockFetch>, call = -1): URL {
  const calls = fn.mock.calls;
  const entry = calls.at(call);
  return new URL(String(entry?.[0]), "http://localhost");
}

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location">{location.pathname + location.search}</div>;
}

export function renderWithProviders(
  ui: ReactElement,
  { route = "/", path = "*" }: { route?: string; path?: string } = {},
) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={path} element={ui} />
          <Route path="*" element={<div>other page</div>} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
