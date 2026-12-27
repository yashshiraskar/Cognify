import Link from "next/link";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { PlaceholderPage } from "@/components/shared/placeholder-page";

export default function LoginPage() {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between border-r border-white/[0.08] bg-gradient-to-br from-[#1f3127] via-[#131b16] to-frame p-12 lg:flex">
        <BrandWordmark />
        <div>
          <h2 className="font-serif text-5xl font-normal uppercase leading-[0.95]">
            DECISIONS
            <br />
            YOU CAN <em className="italic">DEFEND</em>
          </h2>
          <p className="mt-4 max-w-sm text-[13.5px] leading-relaxed text-[#b9c8bf]">
            Every claim linked to a stored source or labelled assumption. Every objection paired
            with an explicit ruling.
          </p>
        </div>
        <div className="font-mono text-[11px] text-[#8fa397]">Supabase Auth · Phase 3</div>
      </div>
      <div className="flex flex-col justify-center px-8 py-12 lg:px-16">
        <Link href="/" className="mb-8 text-xs text-muted hover:text-ivory">
          ← Back to landing
        </Link>
        <PlaceholderPage
          title="Sign In"
          subtitle="Authentication screen wired to Supabase Auth in Phase 3."
          phaseNote="The visual split layout is preserved from the approved prototype. No fake authentication session is simulated."
        />
      </div>
    </div>
  );
}

