import Link from "next/link";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { AuthForm } from "@/features/auth/auth-form";

export default async function SignupPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; error?: string }>;
}) {
  const params = await searchParams;
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between border-r border-white/[0.08] bg-gradient-to-br from-[#1f3629] via-[#15251c] to-frame p-12 lg:flex">
        <BrandWordmark />
        <div>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-3.5 py-1 font-mono text-[10.5px] uppercase tracking-[0.1em] text-[#b8f151]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#b8f151]" />
            Multi-Agent Workspace
          </div>
          <div className="font-serif text-5xl font-normal uppercase leading-[0.95]">
            START <em className="italic text-[#d5f59c]">CLEARER</em>
          </div>
          <p className="mt-4 max-w-sm text-[13.5px] leading-relaxed text-[#b9c8bf]">
            Create your account to submit decisions, track live agent execution, and review
            structured reports.
          </p>
        </div>
        <div className="font-mono text-[11px] text-[#8fa397]">Protected by Supabase Auth</div>
      </div>
      <div className="flex flex-col justify-center bg-canvas px-8 py-12 lg:px-16">
        <Link
          href="/"
          className="mb-8 inline-flex w-fit items-center gap-1.5 rounded-full border border-white/10 bg-surface px-3.5 py-1.5 text-xs text-secondary transition-colors hover:border-white/20 hover:text-ivory"
        >
          ← Back to landing
        </Link>
        <AuthForm mode="signup" nextPath={params.next} callbackError={params.error} />
      </div>
    </div>
  );
}

