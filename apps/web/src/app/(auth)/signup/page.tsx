import Link from "next/link";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { PlaceholderPage } from "@/components/shared/placeholder-page";

export default function SignupPage() {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between border-r border-white/[0.08] bg-gradient-to-br from-[#1f3127] via-[#131b16] to-frame p-12 lg:flex">
        <BrandWordmark />
        <div className="font-serif text-5xl font-normal uppercase leading-[0.95]">
          START <em className="italic">CLEARER</em>
        </div>
        <div className="font-mono text-[11px] text-[#8fa397]">Supabase Auth · Phase 3</div>
      </div>
      <div className="flex flex-col justify-center px-8 py-12 lg:px-16">
        <Link href="/" className="mb-8 text-xs text-muted hover:text-ivory">
          ← Back to landing
        </Link>
        <PlaceholderPage
          title="Create Account"
          subtitle="Account creation and onboarding wired to Supabase Auth in Phase 3."
          phaseNote="Real sign-up flows connect to Supabase Auth and POST /v1/me/onboarding once Phase 3 migrations are live."
        />
      </div>
    </div>
  );
}

