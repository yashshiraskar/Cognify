"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StateBanner } from "@/components/shared/state-banner";
import {
  createSupabaseBrowserClient,
  isSupabasePublicEnvConfigured,
} from "@/lib/supabase/client";

function sanitizeNextPath(raw: string | null | undefined, fallback = "/dashboard"): string {
  if (!raw || typeof raw !== "string") return fallback;
  const trimmed = raw.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//")) return fallback;
  if (trimmed.includes("\\") || /[\u0000-\u001f\u007f]/.test(trimmed)) return fallback;
  try {
    const parsed = new URL(trimmed, "http://localhost");
    if (parsed.origin !== "http://localhost") return fallback;
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return fallback;
  }
}

export interface AuthFormProps {
  mode: "login" | "signup";
  nextPath?: string | null;
  callbackError?: string | null;
}

function toSafeAuthErrorMessage(mode: "login" | "signup", status?: number, code?: string): string {
  if (code === "invalid_credentials" || status === 400) {
    return mode === "login"
      ? "Invalid email or password."
      : "Unable to create account with the provided details.";
  }
  if (code === "email_not_confirmed") {
    return "Please verify your email address before signing in.";
  }
  if (code === "user_already_exists") {
    return "An account with this email already exists.";
  }
  if (status === 429 || code === "over_request_rate_limit") {
    return "Too many attempts. Please wait a moment and try again.";
  }
  return mode === "login"
    ? "Sign-in failed. Please try again."
    : "Account creation failed. Please try again.";
}

export function AuthForm({ mode, nextPath, callbackError }: AuthFormProps) {
  const router = useRouter();
  const safeNext = sanitizeNextPath(nextPath);
  const configured = isSupabasePublicEnvConfigured();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(
    callbackError === "auth_callback_failed"
      ? "The verification link is invalid or has expired. Please try again."
      : null
  );
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setErrorMessage("Enter a valid email address.");
      return;
    }
    if (mode === "signup" && password.length < 8) {
      setErrorMessage("Password must be at least 8 characters long.");
      return;
    }
    if (!password) {
      setErrorMessage("Enter your password.");
      return;
    }
    if (!configured) {
      setErrorMessage(
        "Supabase authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY."
      );
      return;
    }

    setSubmitting(true);
    setErrorMessage(null);
    setInfoMessage(null);

    try {
      const supabase = createSupabaseBrowserClient();

      if (mode === "login") {
        const { error } = await supabase.auth.signInWithPassword({
          email: trimmedEmail,
          password,
        });
        if (error) {
          setErrorMessage(toSafeAuthErrorMessage("login", error.status, error.code));
          return;
        }
        router.replace(safeNext);
        router.refresh();
        return;
      }

      const emailRedirectTo = `${window.location.origin}/auth/callback?next=${encodeURIComponent(safeNext)}`;
      const { data, error } = await supabase.auth.signUp({
        email: trimmedEmail,
        password,
        options: { emailRedirectTo },
      });

      if (error) {
        setErrorMessage(toSafeAuthErrorMessage("signup", error.status, error.code));
        return;
      }

      if (!data.session) {
        setInfoMessage(
          "Account created. Check your inbox and verify your email address before signing in."
        );
        setPassword("");
        return;
      }

      router.replace(safeNext);
      router.refresh();
    } catch {
      setErrorMessage(
        mode === "login"
          ? "Unable to reach the authentication service. Please try again."
          : "Unable to complete registration. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="w-full max-w-sm">
      <div className="mb-8">
        <h1 className="font-serif text-4xl font-normal uppercase tracking-[0.02em] text-ivory">
          {mode === "login" ? "Sign In" : "Create Account"}
        </h1>
        <p className="mt-2 text-[13.5px] leading-relaxed text-secondary">
          {mode === "login"
            ? "Access your decision workspace and saved reports."
            : "Create your Cognify account to start structured decision analyses."}
        </p>
      </div>

      {!configured ? (
        <div className="mb-5">
          <StateBanner
            state="partial"
            title="Authentication not configured"
            description="Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in apps/web/.env.local to enable sign-in."
          />
        </div>
      ) : null}

      {errorMessage ? (
        <div className="mb-5">
          <StateBanner state="failed" title="Authentication error" description={errorMessage} />
        </div>
      ) : null}

      {infoMessage ? (
        <div className="mb-5">
          <StateBanner state="info" title="Verification required" description={infoMessage} />
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div className="space-y-1.5">
          <label htmlFor="auth-email" className="block text-[12px] font-medium text-secondary">
            Email address
          </label>
          <Input
            id="auth-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            disabled={submitting}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@company.com"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="auth-password" className="block text-[12px] font-medium text-secondary">
            Password
          </label>
          <Input
            id="auth-password"
            name="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            required
            minLength={mode === "signup" ? 8 : undefined}
            disabled={submitting}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder={mode === "signup" ? "At least 8 characters" : "Enter your password"}
          />
        </div>

        <Button type="submit" disabled={submitting} className="mt-2 w-full">
          {submitting
            ? mode === "login"
              ? "Signing in..."
              : "Creating account..."
            : mode === "login"
              ? "Sign In"
              : "Create Account"}
        </Button>
      </form>

      <p className="mt-6 text-[13px] text-muted">
        {mode === "login" ? "Need an account? " : "Already have an account? "}
        <Link
          href={
            mode === "login"
              ? `/signup${safeNext !== "/dashboard" ? `?next=${encodeURIComponent(safeNext)}` : ""}`
              : `/login${safeNext !== "/dashboard" ? `?next=${encodeURIComponent(safeNext)}` : ""}`
          }
          className="text-ivory underline underline-offset-4 hover:text-gold"
        >
          {mode === "login" ? "Create one" : "Sign in"}
        </Link>
      </p>
    </div>
  );
}
