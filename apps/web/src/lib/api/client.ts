import { publicEnv } from "@/lib/env";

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

export async function apiGet<T>(path: string, accessToken?: string): Promise<T> {
  const headers: HeadersInit = {
    Accept: "application/json",
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(`${publicEnv.apiUrl}${path}`, {
    method: "GET",
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const err = (await response.json()) as ApiErrorShape;
      message = err.message || message;
    } catch {
      // Keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export function fetchApiHealth(): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/health");
}

export function fetchAgentCatalog(): Promise<AgentCatalogItem[]> {
  return apiGet<AgentCatalogItem[]>("/v1/agents");
}

