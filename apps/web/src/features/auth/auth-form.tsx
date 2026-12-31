"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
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
  variant?: "dark" | "light";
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

export function AuthForm({
  mode,
  nextPath,
  callbackError,
  variant = "dark",
}: AuthFormProps) {
  const router = useRouter();
  const safeNext = sanitizeNextPath(nextPath);
  const configured = isSupabasePublicEnvConfigured();
  const isLight = variant === "light";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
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

  const nextQuery = safeNext !== "/dashboard" ? `?next=${encodeURIComponent(safeNext)}` : "";

  if (isLight) {
    return (
      <div className="w-full">
        <div className="mb-7">
          <h1 className="font-sans text-[1.95rem] font-semibold uppercase tracking-[-0.03em] text-[#121412]">
            {mode === "login" ? "Welcome Back" : "Create Account"}
          </h1>
          <p className="mt-2 text-[14.5px] leading-relaxed text-[#565c53]">
            {mode === "login"
              ? "Sign in to continue your decision-making workspace."
              : "Create your Cognify account to start structured decision analyses."}
          </p>
        </div>

        {!configured ? (
          <div
            role="status"
            className="mb-5 rounded-2xl border border-[#b08922]/30 bg-[#fbf5e3] px-4 py-3.5 text-[13px] text-[#5e470f]"
          >
            <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#7a5d14]">
              Authentication not configured
            </div>
            <p className="mt-1 leading-relaxed">
              Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in
              apps/web/.env.local to enable sign-in.
            </p>
          </div>
        ) : null}

        {errorMessage ? (
          <div
            role="alert"
            className="mb-5 rounded-2xl border border-[#b43c4c]/25 bg-[#fdf1f2] px-4 py-3.5 text-[13px] text-[#7f2330]"
          >
            <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#9b2c3b]">
              Authentication error
            </div>
            <p className="mt-1 leading-relaxed">{errorMessage}</p>
          </div>
        ) : null}

        {infoMessage ? (
          <div
            role="status"
            className="mb-5 rounded-2xl border border-[#15251c]/15 bg-[#eef5ea] px-4 py-3.5 text-[13px] text-[#1d3422]"
          >
            <div className="font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#28512f]">
              Verification required
            </div>
            <p className="mt-1 leading-relaxed">{infoMessage}</p>
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div className="space-y-1.5">
            <label
              htmlFor="auth-email"
              className="block text-[12.5px] font-medium text-[#2c302b]"
            >
              Email address
            </label>
            <input
              id="auth-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              disabled={submitting}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@company.com"
              className="h-11 w-full rounded-xl border border-[#121412]/14 bg-[#faf9f6] px-3.5 text-[14px] text-[#121412] placeholder:text-[#7c8279] transition-all duration-200 hover:border-[#121412]/25 focus-visible:border-[#121412]/45 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b8f151]/70 disabled:cursor-not-allowed disabled:opacity-55"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="auth-password"
              className="block text-[12.5px] font-medium text-[#2c302b]"
            >
              Password
            </label>
            <div className="relative">
              <input
                id="auth-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={mode === "signup" ? 8 : undefined}
                disabled={submitting}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder={
                  mode === "signup" ? "At least 8 characters" : "Enter your password"
                }
                className="h-11 w-full rounded-xl border border-[#121412]/14 bg-[#faf9f6] py-2 pr-11 pl-3.5 text-[14px] text-[#121412] placeholder:text-[#7c8279] transition-all duration-200 hover:border-[#121412]/25 focus-visible:border-[#121412]/45 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b8f151]/70 disabled:cursor-not-allowed disabled:opacity-55"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                disabled={submitting}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute top-1/2 right-2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg text-[#5c6259] transition-colors hover:bg-[#121412]/[0.06] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 disabled:opacity-45"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" strokeWidth={1.75} />
                ) : (
                  <Eye className="h-4 w-4" strokeWidth={1.75} />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="group mt-3 inline-flex h-11 w-full items-center justify-center gap-2 rounded-full bg-[#121412] px-6 text-[14px] font-medium text-[#f6f4ee] shadow-[0_10px_26px_rgba(18,20,18,0.16)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#15251c] hover:shadow-[0_14px_30px_rgba(18,20,18,0.22)] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/40 disabled:pointer-events-none disabled:opacity-50"
          >
            <span>
              {submitting
                ? mode === "login"
                  ? "Signing in..."
                  : "Creating account..."
                : mode === "login"
                  ? "Sign In"
                  : "Create Account"}
            </span>
            {!submitting ? (
              <ArrowRight
                className="h-4 w-4 text-[#b8f151] transition-transform duration-200 group-hover:translate-x-0.5"
                strokeWidth={2}
              />
            ) : null}
          </button>
        </form>

        <p className="mt-6 text-center text-[13.5px] text-[#5c6259]">
          {mode === "login" ? "Don't have an account? " : "Already have an account? "}
          <Link
            href={mode === "login" ? `/signup${nextQuery}` : `/login${nextQuery}`}
            className="font-medium text-[#121412] underline decoration-[#121412]/30 underline-offset-4 transition-colors hover:decoration-[#121412]"
          >
            {mode === "login" ? "Create one." : "Sign in."}
          </Link>
        </p>
      </div>
    );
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
