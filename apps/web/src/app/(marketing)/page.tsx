import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { ApiHealthBadge } from "@/components/shared/api-health-badge";
import { StatusPill } from "@/components/shared/status-pill";
import { Button } from "@/components/ui/button";

export default function MarketingPage() {
  return (
    <div className="min-h-screen overflow-x-hidden bg-canvas text-ivory">
      <header className="sticky top-0 z-40 border-b border-white/[0.05] bg-canvas/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1260px] items-center justify-between gap-4 px-6 py-5 md:px-9">
          <BrandWordmark />
          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-7 text-[12.5px] text-secondary md:flex"
          >
            <Link href="/dashboard" className="transition-colors hover:text-ivory">
              Workspace
            </Link>
            <Link href="/analyses/new" className="transition-colors hover:text-ivory">
              New Decision
            </Link>
            <Link href="/history" className="transition-colors hover:text-ivory">
              History
            </Link>
            <Link href="/projects" className="transition-colors hover:text-ivory">
              Projects
            </Link>
          </nav>
          <div className="flex items-center gap-3 sm:gap-4">
            <ApiHealthBadge />
            <Link
              href="/login"
              className="hidden text-[12.5px] text-secondary transition-colors hover:text-ivory sm:inline"
            >
              Log In
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1260px] px-6 py-16 md:px-9 md:py-24">
        <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
          <div className="max-w-2xl">
            <div className="mb-5 inline-flex items-center gap-3 text-[11px] uppercase tracking-[0.16em] text-muted">
              <span className="h-px w-6 bg-white/30" />
              Think Deeper · Decide Smarter
            </div>
            <h1 className="font-serif text-5xl font-normal uppercase leading-[0.94] tracking-[-0.02em] sm:text-7xl">
              DECIDE
              <br />
              WITH <em className="italic">STRUCTURED</em>
              <br />
              CLARITY
            </h1>
            <p className="mt-6 max-w-md text-[13.5px] leading-[1.65] text-muted">
              Multi-agent decision analysis built on shared evidence, claim-linked objections,
              deterministic financial arithmetic, and explicit confidence tiers.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/dashboard">
                <Button>
                  Open Workspace
                  <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
                </Button>
              </Link>
              <Link href="/analyses/new">
                <Button variant="secondary">Start a Decision</Button>
              </Link>
            </div>
          </div>

          <div className="rounded-[12px] border border-white/[0.08] bg-frame p-6 shadow-[0_34px_90px_rgba(0,0,0,0.68)]">
            <div className="flex items-center justify-between gap-3 border-b border-white/[0.075] pb-4">
              <div>
                <div className="font-mono text-[10.5px] uppercase tracking-[0.1em] text-muted">
                  Pipeline Overview
                </div>
                <h2 className="mt-1 font-serif text-2xl font-normal uppercase text-ivory">
                  Structured Review
                </h2>
              </div>
              <StatusPill tone="source-cited">Source-Cited</StatusPill>
            </div>
            <ol className="mt-5 space-y-3 text-[13px]">
              <li className="flex items-start justify-between gap-4 rounded-[6px] border border-white/[0.07] bg-surface px-4 py-3">
                <div>
                  <div className="font-medium text-ivory">Planner &amp; Evidence</div>
                  <div className="mt-0.5 text-[12px] text-muted">
                    Frames criteria and shares one evidence pack across agents.
                  </div>
                </div>
                <span className="font-mono text-[11px] text-emerald-ink">01</span>
              </li>
              <li className="flex items-start justify-between gap-4 rounded-[6px] border border-white/[0.07] bg-surface px-4 py-3">
                <div>
                  <div className="font-medium text-ivory">Strategy &amp; Financials</div>
                  <div className="mt-0.5 text-[12px] text-muted">
                    Evaluates options alongside Python-computed scenario metrics.
                  </div>
                </div>
                <span className="font-mono text-[11px] text-brass-ink">02</span>
              </li>
              <li className="flex items-start justify-between gap-4 rounded-[6px] border border-white/[0.07] bg-surface px-4 py-3">
                <div>
                  <div className="font-medium text-ivory">Objections &amp; Judgment</div>
                  <div className="mt-0.5 text-[12px] text-muted">
                    Surfaces high-severity challenges and preserves unresolved gaps.
                  </div>
                </div>
                <span className="font-mono text-[11px] text-burgundy-ink">03</span>
              </li>
            </ol>
          </div>
        </div>

        <section className="mt-20 md:mt-24">
          <div className="mb-8 text-center">
            <h2 className="font-serif text-3xl font-normal uppercase tracking-[0.02em] text-ivory sm:text-4xl">
              How It Works
            </h2>
            <p className="mx-auto mt-2 max-w-lg text-[13px] text-muted">
              Every recommendation separates cited sources from estimates, assumptions, and
              opinions so you can audit the reasoning before acting.
            </p>
          </div>

          <div className="grid gap-5 md:grid-cols-3">
            <div className="rounded-[8px] border border-white/[0.08] bg-emerald-panel p-6">
              <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-emerald-ink">
                Shared Evidence
              </div>
              <h3 className="mt-2 font-serif text-2xl font-normal uppercase text-ivory">
                Source-Cited Claims
              </h3>
              <p className="mt-2 text-[12.5px] leading-relaxed text-[#c6d6cd]">
                Claims referencing supplied sources are explicitly labeled{" "}
                <code className="font-mono text-ivory">source-cited</code> rather than claiming
                independent verification.
              </p>
            </div>
            <div className="rounded-[8px] border border-white/[0.08] bg-burgundy-panel p-6">
              <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-burgundy-ink">
                Structured Challenge
              </div>
              <h3 className="mt-2 font-serif text-2xl font-normal uppercase text-ivory">
                Visible Objections
              </h3>
              <p className="mt-2 text-[12.5px] leading-relaxed text-[#e6c6cd]">
                High-severity objections trigger a single bounded revision and carry explicit
                rulings into the final report.
              </p>
            </div>
            <div className="rounded-[8px] border border-white/[0.08] bg-brass-panel p-6">
              <div className="font-mono text-[11px] uppercase tracking-[0.08em] text-brass-ink">
                Deterministic Math
              </div>
              <h3 className="mt-2 font-serif text-2xl font-normal uppercase text-ivory">
                Honest Confidence
              </h3>
              <p className="mt-2 text-[12.5px] leading-relaxed text-[#dfd0b4]">
                Financial scenario arithmetic runs in Python, and confidence tiers follow explicit
                rules instead of invented percentages.
              </p>
            </div>
          </div>
        </section>

        <section className="mt-16 rounded-[8px] border border-white/[0.08] bg-surface px-6 py-5 text-[12.5px] text-muted sm:flex sm:items-center sm:justify-between sm:gap-6">
          <p className="leading-relaxed">
            <span className="font-medium text-secondary">Honest limitations:</span> Cognify checks
            citation existence against supplied sources, not real-world truth. Always review
            assumptions and missing evidence before high-stakes decisions.
          </p>
          <div className="mt-4 flex shrink-0 items-center gap-2 sm:mt-0">
            <StatusPill tone="assumption">Assumption</StatusPill>
            <StatusPill tone="estimate">Estimate</StatusPill>
            <StatusPill tone="unresolved">Unresolved</StatusPill>
          </div>
        </section>
      </main>
    </div>
  );
}
