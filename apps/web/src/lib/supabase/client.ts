import { createBrowserClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";
import { publicEnv } from "@/lib/env";

export function isSupabasePublicEnvConfigured(): boolean {
  return Boolean(publicEnv.supabaseUrl.trim() && publicEnv.supabasePublishableKey.trim());
}

export function getSupabasePublicConfig(): { url: string; publishableKey: string } {
  const url = publicEnv.supabaseUrl.trim();
  const publishableKey = publicEnv.supabasePublishableKey.trim();
  if (!url || !publishableKey) {
    throw new Error(
      "Supabase authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY."
    );
  }
  return { url, publishableKey };
}

export function createSupabaseBrowserClient(): SupabaseClient {
  const { url, publishableKey } = getSupabasePublicConfig();
  return createBrowserClient(url, publishableKey);
}
