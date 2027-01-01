import { publicEnv } from "@/lib/env";
import {
  createSupabaseBrowserClient,
  isSupabasePublicEnvConfigured,
} from "@/lib/supabase/client";

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  database_configured: boolean;
  timestamp: string;
}

export interface AgentCatalogItem {
  key: string;
  name: string;
  description: string;
  tools: string[];
  required_in_quick: boolean;
  required_in_standard_deep: boolean;
  code_only: boolean;
}

export interface ApiErrorShape {
  code: string;
  message: string;
  request_id: string;
  fields?: Record<string, string> | null;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;
  readonly fields: Record<string, string> | null;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    requestId?: string;
    fields?: Record<string, string> | null;
  }) {
    super(params.message);
    this.name = "ApiClientError";
    this.status = params.status;
    this.code = params.code;
    this.requestId = params.requestId ?? "";
    this.fields = params.fields ?? null;
  }
}

export interface ApiRequestOptions {
  auth?: boolean;
  accessToken?: string;
  idempotencyKey?: string;
  headers?: HeadersInit;
  retryOnUnauthorized?: boolean;
  tokenProvider?: () => Promise<string | null>;
  tokenRefresher?: () => Promise<string | null>;
}

export async function getBrowserAccessToken(): Promise<string | null> {
  if (typeof window === "undefined" || !isSupabasePublicEnvConfigured()) return null;
  try {
    const supabase = createSupabaseBrowserClient();
    const { data } = await supabase.auth.getSession();
    return data.session?.access_token ?? null;
  } catch {
    return null;
  }
}

export async function refreshBrowserAccessToken(): Promise<string | null> {
  if (typeof window === "undefined" || !isSupabasePublicEnvConfigured()) return null;
  try {
    const supabase = createSupabaseBrowserClient();
    const { data, error } = await supabase.auth.refreshSession();
    if (error) return null;
    return data.session?.access_token ?? null;
  } catch {
    return null;
  }
}

async function parseApiError(response: Response): Promise<ApiClientError> {
  let code = "request_failed";
  let message = `Request failed (${response.status})`;
  let requestId = response.headers.get("x-request-id") ?? "";
  let fields: Record<string, string> | null = null;

  try {
    const payload = (await response.json()) as Partial<ApiErrorShape>;
    if (typeof payload.code === "string" && payload.code) code = payload.code;
    if (typeof payload.message === "string" && payload.message) message = payload.message;
    if (typeof payload.request_id === "string" && payload.request_id) {
      requestId = payload.request_id;
    }
    if (payload.fields && typeof payload.fields === "object") {
      fields = payload.fields;
    }
  } catch {
    return new ApiClientError({ status: response.status, code, message, requestId, fields });
  }

  return new ApiClientError({ status: response.status, code, message, requestId, fields });
}

async function executeRequest<T>(
  method: "GET" | "POST" | "PATCH" | "DELETE",
  path: string,
  body: unknown,
  options: ApiRequestOptions
): Promise<T> {
  const tokenProvider = options.tokenProvider ?? getBrowserAccessToken;
  const tokenRefresher = options.tokenRefresher ?? refreshBrowserAccessToken;
  const wantsAuth = Boolean(options.auth || options.accessToken);
  const canRetry =
    wantsAuth &&
    (options.retryOnUnauthorized ??
      (method === "GET" ||
        method === "PATCH" ||
        method === "DELETE" ||
        Boolean(options.idempotencyKey)));
  const hasJsonBody = method === "POST" || method === "PATCH";

  let token: string | null = options.accessToken ?? null;
  if (!token && options.auth) {
    token = await tokenProvider();
  }

  const send = async (bearerToken: string | null): Promise<Response> => {
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");
    if (hasJsonBody) {
      headers.set("Content-Type", "application/json");
    }
    if (options.idempotencyKey) {
      headers.set("Idempotency-Key", options.idempotencyKey);
    }
    if (bearerToken) {
      headers.set("Authorization", `Bearer ${bearerToken}`);
    }

    return fetch(`${publicEnv.apiUrl}${path}`, {
      method,
      headers,
      body: hasJsonBody ? JSON.stringify(body ?? {}) : undefined,
      cache: "no-store",
    });
  };

  let response = await send(token);

  if (response.status === 401 && canRetry) {
    const refreshedToken = await tokenRefresher();
    if (refreshedToken) {
      response = await send(refreshedToken);
    }
  }

  if (!response.ok) {
    throw await parseApiError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function apiGet<T>(
  path: string,
  accessTokenOrOptions?: string | ApiRequestOptions
): Promise<T> {
  const options: ApiRequestOptions =
    typeof accessTokenOrOptions === "string"
      ? { accessToken: accessTokenOrOptions, auth: true }
      : (accessTokenOrOptions ?? {});
  return executeRequest<T>("GET", path, undefined, options);
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  options: ApiRequestOptions = {}
): Promise<T> {
  return executeRequest<T>("POST", path, body, options);
}

export async function apiPatch<T>(
  path: string,
  body: unknown,
  options: ApiRequestOptions = {}
): Promise<T> {
  return executeRequest<T>("PATCH", path, body, options);
}

export async function apiDelete(
  path: string,
  options: ApiRequestOptions = {}
): Promise<void> {
  await executeRequest<void>("DELETE", path, undefined, options);
}

const HEALTH_CACHE_TTL_MS = 15_000;
const AGENT_CATALOG_CACHE_TTL_MS = 60_000;

interface PublicCacheEntry<T> {
  data: T;
  expiresAt: number;
}

let healthCache: PublicCacheEntry<HealthResponse> | null = null;
let healthInFlight: Promise<HealthResponse> | null = null;
let catalogCache: PublicCacheEntry<AgentCatalogItem[]> | null = null;
let catalogInFlight: Promise<AgentCatalogItem[]> | null = null;

export function fetchApiHealth(options?: { bypassCache?: boolean }): Promise<HealthResponse> {
  const bypass = Boolean(options?.bypassCache);
  if (!bypass && healthCache && healthCache.expiresAt > Date.now()) {
    return Promise.resolve(healthCache.data);
  }
  if (!bypass && healthInFlight) {
    return healthInFlight;
  }
  const request = apiGet<HealthResponse>("/health")
    .then((data) => {
      healthCache = { data, expiresAt: Date.now() + HEALTH_CACHE_TTL_MS };
      return data;
    })
    .finally(() => {
      if (healthInFlight === request) {
        healthInFlight = null;
      }
    });
  healthInFlight = request;
  return request;
}

export function fetchAgentCatalog(options?: { bypassCache?: boolean }): Promise<AgentCatalogItem[]> {
  const bypass = Boolean(options?.bypassCache);
  if (!bypass && catalogCache && catalogCache.expiresAt > Date.now()) {
    return Promise.resolve(catalogCache.data);
  }
  if (!bypass && catalogInFlight) {
    return catalogInFlight;
  }
  const request = apiGet<AgentCatalogItem[]>("/v1/agents")
    .then((data) => {
      catalogCache = { data, expiresAt: Date.now() + AGENT_CATALOG_CACHE_TTL_MS };
      return data;
    })
    .finally(() => {
      if (catalogInFlight === request) {
        catalogInFlight = null;
      }
    });
  catalogInFlight = request;
  return request;
}

