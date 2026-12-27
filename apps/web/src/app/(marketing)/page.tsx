import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { ApiHealthBadge } from "@/components/shared/api-health-badge";
import { Button } from "@/components/ui/button";

export default function MarketingPage() {
  return (
    <div className="min-h-screen bg-canvas text-ivory">
      <header className="sticky top-0 z-40 border-b border-white/[0.05] bg-canvas/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1260px] items-center justify-between px-9 py-5">
          <BrandWordmark />
          <nav className="hidden items-center gap-7 text-[12.5px] text-secondary md:flex">
            <Link href="/dashboard" className="hover:text-ivory">
              Workspace
            </Link>
            <Link href="/analyses/new" className="hover:text-ivory">
              New Decision
            </Link>
            <Link href="/history" className="hover:text-ivory">
              History
            </Link>
            <Link href="/projects" className="hover:text-ivory">
              Projects
            </Link>
          </nav>
          <div className="flex items-center gap-4">
            <ApiHealthBadge />
            <Link href="/login" className="hidden text-[12.5px] text-secondary hover:text-ivory sm:inline">
              Log In
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1260px] px-9 py-20">
        <div className="max-w-2xl">
          <div className="mb-5 inline-flex items-center gap-3 text-[11px] uppercase tracking-[0.16em] text-muted">
            <span className="h-px w-6 bg-white/30" />
            Think Deeper · Decide Smarter
          </div>
          <h1 className="font-serif text-6xl font-normal uppercase leading-[0.92] tracking-[-0.02em] sm:text-7xl">
            DECIDE
            <br />
            WITH <em className="italic">VERIFIED</em>
            <br />
            CLARITY
          </h1>
          <p className="mt-6 max-w-md text-[13.5px] leading-[1.65] text-muted">
            Multi-agent decision intelligence with shared evidence, claim-linked objections, and
            deterministic confidence tiers. This Next.js foundation preserves the approved dark
            editorial design tokens from <code className="font-mono text-secondary">docs/DESIGN_SYSTEM.md</code>.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link href="/dashboard">
              <Button>
                Open Workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
            <Link href="/analyses/new">
              <Button variant="secondary">New Decision Shell</Button>
            </Link>
          </div>
        </div>

        <section className="mt-20 grid gap-5 md:grid-cols-3">
          <div className="rounded-[8px] border border-white/[0.08] bg-emerald-panel p-6">
            <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-emerald-ink">
              Phase 1 · Live Foundation
            </div>
            <h2 className="mt-2 font-serif text-2xl font-normal uppercase">
              Evidence Architecture
            </h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-[#c6d6cd]">
              Separate Next.js frontend and FastAPI backend with shared error envelope, CORS, and
              versioned <code className="font-mono">/v1</code> routing.
            </p>
          </div>
          <div className="rounded-[8px] border border-white/[0.08] bg-burgundy-panel p-6">
            <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-burgundy-ink">
              Security First
            </div>
            <h2 className="mt-2 font-serif text-2xl font-normal uppercase">
              Isolated Secrets & RLS
            </h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-[#e6c6cd]">
              Supabase PostgreSQL migrations enable RLS on every table with composite cross-user
              foreign keys and backend-only secret storage.
            </p>
          </div>
          <div className="rounded-[8px] border border-white/[0.08] bg-brass-panel p-6">
            <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-brass-ink">
              Next Milestone
            </div>
            <h2 className="mt-2 font-serif text-2xl font-normal uppercase">
              Phase 2 · AI Core
            </h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-[#dfd0b4]">
              LangGraph fixed DAG, Pydantic schemas, single-prompt baseline, and evaluation across
              10 fixed decision cases before full UI wiring.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}

