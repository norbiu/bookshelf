import { ro } from "../i18n/ro";
import type { ErrorBody } from "./types";

/** An error returned by the API, carrying the stable code and the Romanian message. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: NonNullable<ErrorBody["error"]["details"]>;

  constructor(status: number, code: string, message: string, details?: ErrorBody["error"]["details"]) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details ?? {};
  }
}

let csrfToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

/** Called whenever a request fails with 401, so the app can return to the login screen. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

type Params = Record<string, string | number | boolean | undefined | null>;

export function buildQuery(params: Params): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown; params?: Params } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET" && csrfToken) headers["X-CSRF-Token"] = csrfToken;

  let response: Response;
  try {
    response = await fetch(`/api${path}${buildQuery(options.params ?? {})}`, {
      method,
      headers,
      credentials: "same-origin",
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "network_error", ro.common.networkError);
  }

  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const body = data as ErrorBody | null;
    const error = new ApiError(
      response.status,
      body?.error?.code ?? "http_error",
      body?.error?.message ?? ro.common.unexpectedError,
      body?.error?.details,
    );
    if (response.status === 401 && path !== "/auth/login" && path !== "/auth/me") {
      onUnauthorized?.();
    }
    throw error;
  }
  return data as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return ro.common.unexpectedError;
}
