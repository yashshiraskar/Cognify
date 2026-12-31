import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Compass,
  FileText,
  Scale,
  Search,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { LandingNav } from "@/components/shared/landing-nav";
import { Reveal } from "@/components/shared/reveal";

const COLLAB_AGENTS = [
  {
    key: "research",
    role: "Research Agent",
    note: "Gathers shared sources and separates citations from assumptions.",
    icon: Search,
    badge: "Source-cited",
    badgeClass: "bg-[#15251c]/8 text-[#15251c]",
    floatClass: "animate-float-soft",
  },
  {
    key: "financial",
    role: "Financial Analyst",
    note: "Runs deterministic scenario arithmetic in Python.",
    icon: BarChart3,
    badge: "Structured math",
    badgeClass: "bg-[#e7efe9] text-[#1f422e]",
    floatClass: "animate-float-delayed",
  },
  {
    key: "strategist",
    role: "Strategist",
    note: "Maps trade-offs, upside scenarios, and viable alternatives.",
    icon: Compass,
    badge: "Options mapped",
    badgeClass: "bg-[#ece8de] text-[#3a3f38]",
    floatClass: "animate-float-soft",
  },
  {
    key: "advocate",
    role: "Devil's Advocate",
    note: "Challenges hidden assumptions with claim-linked objections.",
    icon: ShieldAlert,
    badge: "Challenged",
    badgeClass: "bg-[#b8f151]/55 text-[#121412]",
    floatClass: "animate-float-delayed",
  },
  {
    key: "judge",
    role: "Judge & Verifier",
    note: "Pairs rulings with explicit citation checks and confidence rules.",
    icon: Scale,
    badge: "Reviewed",
    badgeClass: "bg-[#15251c] text-[#b8f151]",
    floatClass: "animate-float-soft",
  },
] as const;

const WORKFLOW_STEPS = [
  {
    num: "01",
    title: "Define your decision",
    description:
      "Frame your question, category, constraints, and analysis depth in a focused workspace.",
  },
  {
    num: "02",
    title: "AI agents investigate",
    description:
      "Specialized agents examine evidence, financial scenarios, and strategic trade-offs from one shared pack.",
  },
  {
    num: "03",
    title: "Agents challenge assumptions",
    description:
      "A dedicated Devil's Advocate surfaces weak logic and triggers a bounded revision round.",
  },
  {
    num: "04",
    title: "Findings are verified",
    description:
      "Citation existence checks separate source-cited claims from estimates, assumptions, and unresolved gaps.",
  },
  {
    num: "05",
    title: "Receive a structured report",
    description:
      "Open a clean, auditable decision report with rulings, trade-offs, and explicit confidence tiers.",
  },
] as const;

export default function MarketingPage() {
  return (
    <div className="min-h-screen overflow-x-hidden bg-[#f6f4ee] text-[#121412]">
      <LandingNav />

      <main>
        <section className="relative overflow-hidden bg-paper-grid pt-32 pb-20 sm:pt-36 md:pt-40 md:pb-28">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-24 left-1/2 h-[420px] w-[720px] -translate-x-1/2 rounded-full bg-[#b8f151]/22 blur-[96px]"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-[#f6f4ee] to-transparent"
          />

          <div className="relative mx-auto max-w-[1160px] px-5 sm:px-6">
            <div className="mx-auto max-w-4xl text-center">
              <div className="animate-fade-up inline-flex items-center gap-2 rounded-full border border-[#121412]/10 bg-white/80 px-4 py-1.5 text-[12px] font-medium text-[#2f342d] shadow-[0_4px_16px_rgba(18,20,18,0.04)] backdrop-blur-sm">
                <span className="h-2 w-2 rounded-full bg-[#8ad11b] animate-pulse-soft" />
                Multi-Agent Decision Intelligence
              </div>

              <h1 className="animate-fade-up-1 mt-7 font-sans text-[2.95rem] font-semibold leading-[1.02] tracking-[-0.04em] text-[#121412] sm:text-6xl md:text-[4.85rem]">
                Think Deeper.
                <br />
                <span className="relative inline-block">
                  Decide{" "}
                  <span className="font-serif italic font-normal tracking-[-0.02em] text-[#15251c]">
                    Smarter.
                  </span>
                  <span
                    aria-hidden="true"
                    className="absolute inset-x-1 bottom-1 -z-10 h-3 rounded-full bg-[#b8f151]/75 sm:bottom-2 sm:h-4"
                  />
                </span>
              </h1>

              <p className="animate-fade-up-2 mx-auto mt-6 max-w-2xl text-[1.15rem] font-medium tracking-[-0.015em] text-[#2b3029] sm:text-[1.35rem]">
                Complex decisions deserve more than a single AI response.
              </p>

              <p className="animate-fade-up-2 mx-auto mt-4 max-w-2xl text-[15px] leading-[1.7] text-[#565c53] sm:text-[16px]">
                Cognify brings specialized AI agents together to research, challenge, analyze
                and verify your decisions &mdash; giving you structured insights backed by
                evidence.
              </p>

              <div className="animate-fade-up-3 mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
                <Link
                  href="/analyses/new"
                  className="group inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#121412] px-7 py-3.5 text-[14.5px] font-medium text-[#f6f4ee] shadow-[0_12px_32px_rgba(18,20,18,0.18)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#15251c] hover:shadow-[0_16px_38px_rgba(18,20,18,0.24)] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/40 sm:w-auto"
                >
                  Start a Decision
                  <ArrowRight
                    className="h-4 w-4 text-[#b8f151] transition-transform duration-200 group-hover:translate-x-1"
                    strokeWidth={2}
                  />
                </Link>
                <a
                  href="#how-it-works"
                  className="inline-flex w-full items-center justify-center gap-2 rounded-full border border-[#121412]/14 bg-white/85 px-7 py-3.5 text-[14.5px] font-medium text-[#121412] shadow-[0_4px_14px_rgba(18,20,18,0.05)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#121412]/25 hover:bg-white active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30 sm:w-auto"
                >
                  Explore How It Works
                </a>
              </div>
            </div>

            <div
              id="product"
              className="animate-fade-up-3 relative mx-auto mt-16 max-w-[1060px] scroll-mt-28 sm:mt-20"
            >
              <div className="rounded-[28px] border border-[#121412]/10 bg-white/90 p-4 shadow-[0_32px_80px_rgba(18,20,18,0.09)] backdrop-blur-sm sm:p-7 md:p-8">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#121412]/8 pb-4">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-2.5 w-2.5 rounded-full bg-[#b8f151]" />
                    <span className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#52584f]">
                      Collaborative Analysis Canvas
                    </span>
                  </div>
                  <span className="rounded-full border border-[#121412]/10 bg-[#f6f4ee] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#4e544b]">
                    Illustrative preview
                  </span>
                </div>

                <div className="relative mt-6 grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)_minmax(0,1fr)] lg:items-center">
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 100 100"
                    preserveAspectRatio="none"
                    className="pointer-events-none absolute inset-0 hidden h-full w-full lg:block"
                  >
                    <path
                      d="M 28 24 C 35 24, 34 50, 41 50"
                      fill="none"
                      stroke="rgba(21,37,28,0.22)"
                      strokeWidth="0.45"
                      strokeDasharray="2 2"
                      className="animate-dash-flow"
                    />
                    <path
                      d="M 28 76 C 35 76, 34 50, 41 50"
                      fill="none"
                      stroke="rgba(21,37,28,0.22)"
                      strokeWidth="0.45"
                      strokeDasharray="2 2"
                      className="animate-dash-flow"
                    />
                    <path
                      d="M 59 50 C 66 50, 65 20, 72 20"
                      fill="none"
                      stroke="rgba(21,37,28,0.22)"
                      strokeWidth="0.45"
                      strokeDasharray="2 2"
                      className="animate-dash-flow"
                    />
                    <path
                      d="M 59 50 L 72 50"
                      fill="none"
                      stroke="rgba(138,209,27,0.75)"
                      strokeWidth="0.55"
                      strokeDasharray="2 2"
                      className="animate-dash-flow"
                    />
                    <path
                      d="M 59 50 C 66 50, 65 80, 72 80"
                      fill="none"
                      stroke="rgba(21,37,28,0.22)"
                      strokeWidth="0.45"
                      strokeDasharray="2 2"
                      className="animate-dash-flow"
                    />
                  </svg>

                  <div className="relative z-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
                    {COLLAB_AGENTS.slice(0, 2).map((agent) => {
                      const Icon = agent.icon;
                      return (
                        <div
                          key={agent.key}
                          className={`hover-lift rounded-[20px] border border-[#121412]/10 bg-[#f6f4ee] p-4 shadow-[0_8px_24px_rgba(18,20,18,0.04)] ${agent.floatClass}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-[#15251c] shadow-sm">
                              <Icon className="h-4 w-4" strokeWidth={1.75} />
                            </span>
                            <span
                              className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-[0.06em] ${agent.badgeClass}`}
                            >
                              {agent.badge}
                            </span>
                          </div>
                          <div className="mt-3 text-[14px] font-semibold text-[#121412]">
                            {agent.role}
                          </div>
                          <p className="mt-1 text-[12.5px] leading-relaxed text-[#565c53]">
                            {agent.note}
                          </p>
                        </div>
                      );
                    })}
                  </div>

                  <div className="relative z-10 rounded-[24px] bg-[#15251c] p-6 text-[#f6f4ee] shadow-[0_24px_56px_rgba(21,37,28,0.28)]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#b8f151]">
                        <Sparkles className="h-3 w-3" strokeWidth={2} />
                        Central Decision
                      </span>
                      <span className="font-mono text-[10.5px] text-white/60">
                        Standard depth
                      </span>
                    </div>
                    <h2 className="mt-4 font-serif text-[1.65rem] font-normal leading-[1.18] tracking-[-0.01em] text-white">
                      Should we expand into a new regional market this year or deepen our
                      existing core?
                    </h2>
                    <div className="mt-5 space-y-2.5 rounded-[16px] border border-white/10 bg-white/[0.05] p-4">
                      <div className="flex items-center justify-between text-[11.5px]">
                        <span className="font-mono uppercase tracking-[0.06em] text-white/70">
                          Workflow Progress
                        </span>
                        <span className="font-mono text-[#b8f151]">Synthesis ready</span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/12">
                        <div className="h-full w-4/5 rounded-full bg-[#b8f151]" />
                      </div>
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {["Evidence Pack", "Objection Ruling", "Report Draft"].map((tag) => (
                          <span
                            key={tag}
                            className="rounded-full border border-white/12 bg-white/[0.06] px-2.5 py-0.5 text-[11px] text-white/80"
                          >
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="relative z-10 grid gap-4 sm:grid-cols-3 lg:grid-cols-1">
                    {COLLAB_AGENTS.slice(2).map((agent) => {
                      const Icon = agent.icon;
                      return (
                        <div
                          key={agent.key}
                          className={`hover-lift rounded-[20px] border border-[#121412]/10 bg-[#f6f4ee] p-4 shadow-[0_8px_24px_rgba(18,20,18,0.04)] ${agent.floatClass}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-[#15251c] shadow-sm">
                              <Icon className="h-4 w-4" strokeWidth={1.75} />
                            </span>
                            <span
                              className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-[0.06em] ${agent.badgeClass}`}
                            >
                              {agent.badge}
                            </span>
                          </div>
                          <div className="mt-2.5 text-[14px] font-semibold text-[#121412]">
                            {agent.role}
                          </div>
                          <p className="mt-1 text-[12px] leading-relaxed text-[#565c53]">
                            {agent.note}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section
          id="features"
          className="scroll-mt-24 bg-[#f6f4ee] py-20 md:py-28"
        >
          <div className="mx-auto max-w-[1160px] px-5 sm:px-6">
            <Reveal className="max-w-2xl">
              <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#52584f]">
                Product Showcase
              </div>
              <h2 className="mt-3 font-sans text-3xl font-semibold tracking-[-0.03em] text-[#121412] sm:text-5xl">
                Built for decisions that deserve scrutiny.
              </h2>
              <p className="mt-4 text-[15.5px] leading-[1.7] text-[#565c53]">
                Every stage separates facts from assumptions, exposes counterarguments, and
                produces a report you can review with confidence.
              </p>
            </Reveal>

            <div className="mt-12 grid gap-5 md:grid-cols-6">
              <Reveal className="md:col-span-4">
                <article className="hover-lift flex h-full flex-col justify-between rounded-[26px] bg-[#15251c] p-7 text-white shadow-[0_18px_46px_rgba(21,37,28,0.16)] sm:p-9">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-white/10 px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#b8f151]">
                      01 &middot; Orchestration
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em] sm:text-3xl">
                      Multi-Agent Intelligence
                    </h3>
                    <p className="mt-3 max-w-xl text-[14.5px] leading-[1.68] text-white/75">
                      Instead of one opaque reply, Cognify coordinates specialized roles
                      covering planning, research, financial modeling, strategy, objection
                      review, judgment, and citation verification.
                    </p>
                  </div>
                  <div className="mt-8 grid gap-2.5 sm:grid-cols-3">
                    {["Planner", "Research", "Financial", "Strategist", "Devil's Advocate", "Judge & Verifier"].map(
                      (role) => (
                        <div
                          key={role}
                          className="rounded-2xl border border-white/10 bg-white/[0.06] px-4 py-3 text-[13px] font-medium text-white/90"
                        >
                          <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-[#b8f151]" />
                          {role}
                        </div>
                      )
                    )}
                  </div>
                </article>
              </Reveal>

              <Reveal delayMs={80} className="md:col-span-2">
                <article className="hover-lift flex h-full flex-col justify-between rounded-[26px] border border-[#121412]/10 bg-white p-7 shadow-[0_10px_32px_rgba(18,20,18,0.05)]">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-[#f0ede6] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#3a3f38]">
                      02 &middot; Evidence
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em] text-[#121412]">
                      Evidence-Based Research
                    </h3>
                    <p className="mt-3 text-[14px] leading-[1.65] text-[#565c53]">
                      Shared sources are tracked across the analysis so cited findings never
                      blend silently with unverified guesses.
                    </p>
                  </div>
                  <div className="mt-7 space-y-2.5 rounded-2xl bg-[#f6f4ee] p-4">
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="font-medium text-[#121412]">Market size note</span>
                      <span className="rounded-full bg-[#15251c] px-2.5 py-0.5 font-mono text-[10px] text-[#b8f151]">
                        source-cited
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="font-medium text-[#121412]">Hiring timeline</span>
                      <span className="rounded-full border border-[#121412]/14 bg-white px-2.5 py-0.5 font-mono text-[10px] text-[#4a4f48]">
                        assumption
                      </span>
                    </div>
                  </div>
                </article>
              </Reveal>

              <Reveal delayMs={60} className="md:col-span-2">
                <article className="hover-lift flex h-full flex-col justify-between rounded-[26px] border border-[#121412]/10 bg-[#ece8de] p-7 shadow-[0_10px_28px_rgba(18,20,18,0.04)]">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-white/80 px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#3a3f38]">
                      03 &middot; Options
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em] text-[#121412]">
                      Strategic Analysis
                    </h3>
                    <p className="mt-3 text-[14px] leading-[1.65] text-[#4a4f48]">
                      Compare paths side by side with clear risks, opportunities, and
                      scenario-based financial arithmetic executed in Python.
                    </p>
                  </div>
                  <div className="mt-7 grid grid-cols-2 gap-2 text-[12px]">
                    <div className="rounded-2xl bg-white/85 p-3">
                      <div className="font-mono text-[10px] uppercase text-[#5c6259]">
                        Upside
                      </div>
                      <div className="mt-1 font-medium text-[#121412]">New reach</div>
                    </div>
                    <div className="rounded-2xl bg-white/85 p-3">
                      <div className="font-mono text-[10px] uppercase text-[#5c6259]">
                        Risk
                      </div>
                      <div className="mt-1 font-medium text-[#121412]">Execution drag</div>
                    </div>
                  </div>
                </article>
              </Reveal>

              <Reveal delayMs={120} className="md:col-span-2">
                <article className="hover-lift flex h-full flex-col justify-between rounded-[26px] bg-[#b8f151] p-7 text-[#121412] shadow-[0_14px_36px_rgba(159,224,46,0.28)]">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-[#121412]/10 px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#121412]">
                      04 &middot; Challenge
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em]">
                      Devil&rsquo;s Advocate
                    </h3>
                    <p className="mt-3 text-[14px] leading-[1.65] text-[#22291c]">
                      Weak arguments and optimistic assumptions are actively challenged.
                      High-severity objections carry explicit rulings into the final verdict.
                    </p>
                  </div>
                  <div className="mt-7 rounded-2xl border border-[#121412]/12 bg-[#121412] px-4 py-3 text-[12.5px] text-[#f6f4ee]">
                    <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-[#b8f151]">
                      Objection logged
                    </span>
                    <div className="mt-1 text-white/90">
                      Customer acquisition assumptions require sensitivity bounds.
                    </div>
                  </div>
                </article>
              </Reveal>

              <Reveal delayMs={160} className="md:col-span-2">
                <article className="hover-lift flex h-full flex-col justify-between rounded-[26px] bg-[#161816] p-7 text-[#f6f4ee] shadow-[0_16px_42px_rgba(18,20,18,0.18)]">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-white/10 px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#b8f151]">
                      06 &middot; Verification
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em]">
                      Verification &amp; Confidence
                    </h3>
                    <p className="mt-3 text-[14px] leading-[1.65] text-white/75">
                      Outputs are checked for citation existence against supplied sources,
                      with explicit confidence tiers instead of invented percentages.
                    </p>
                  </div>
                  <div className="mt-7 flex flex-wrap gap-2">
                    {["low", "medium", "high"].map((tier) => (
                      <span
                        key={tier}
                        className={`rounded-full px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] ${
                          tier === "medium"
                            ? "bg-[#b8f151] text-[#121412]"
                            : "border border-white/15 text-white/75"
                        }`}
                      >
                        {tier}
                      </span>
                    ))}
                  </div>
                </article>
              </Reveal>

              <Reveal delayMs={80} className="md:col-span-6">
                <article className="hover-lift grid gap-6 rounded-[26px] border border-[#121412]/10 bg-white p-7 shadow-[0_14px_40px_rgba(18,20,18,0.06)] sm:p-9 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:items-center">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-[#f0ede6] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#3a3f38]">
                      05 &middot; Output
                    </span>
                    <h3 className="mt-5 font-sans text-2xl font-semibold tracking-[-0.02em] text-[#121412] sm:text-3xl">
                      Structured Decision Reports
                    </h3>
                    <p className="mt-3 text-[14.5px] leading-[1.68] text-[#565c53]">
                      Receive a clean, readable report that organizes executive conclusions,
                      key trade-offs, objections, rulings, and open questions in one persistent
                      record you can revisit anytime.
                    </p>
                    <Link
                      href="/analyses/new"
                      className="group mt-6 inline-flex items-center gap-1.5 text-[14px] font-semibold text-[#121412] transition-colors hover:text-[#15251c]"
                    >
                      Create your first report
                      <ArrowRight
                        className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1"
                        strokeWidth={2}
                      />
                    </Link>
                  </div>

                  <div className="rounded-[22px] border border-[#121412]/10 bg-[#f6f4ee] p-5 sm:p-6">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#121412]/10 pb-3.5">
                      <div className="flex items-center gap-2 text-[13px] font-semibold text-[#121412]">
                        <FileText className="h-4 w-4 text-[#15251c]" strokeWidth={1.75} />
                        Decision Report Structure
                      </div>
                      <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-[#5c6259]">
                        Illustrative layout
                      </span>
                    </div>
                    <div className="mt-4 space-y-2.5">
                      {[
                        {
                          label: "Executive recommendation",
                          status: "Included",
                        },
                        {
                          label: "Supporting evidence & citations",
                          status: "Separated",
                        },
                        {
                          label: "Devil's advocate objections & rulings",
                          status: "Tracked",
                        },
                        {
                          label: "Confidence tier & unresolved gaps",
                          status: "Explicit",
                        },
                      ].map((row) => (
                        <div
                          key={row.label}
                          className="flex items-center justify-between gap-3 rounded-xl bg-white px-4 py-3 text-[13px] shadow-[0_2px_10px_rgba(18,20,18,0.03)]"
                        >
                          <span className="flex items-center gap-2.5 font-medium text-[#121412]">
                            <CheckCircle2
                              className="h-4 w-4 shrink-0 text-[#4f8a12]"
                              strokeWidth={2}
                            />
                            {row.label}
                          </span>
                          <span className="shrink-0 font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#5c6259]">
                            {row.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </article>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          id="how-it-works"
          className="relative scroll-mt-24 overflow-hidden border-y border-[#121412]/8 bg-[#efece4] py-20 md:py-28"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-paper-dots opacity-55"
          />
          <div className="relative mx-auto max-w-[1160px] px-5 sm:px-6">
            <Reveal className="mx-auto max-w-2xl text-center">
              <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#52584f]">
                How Cognify Works
              </div>
              <h2 className="mt-3 font-sans text-3xl font-semibold tracking-[-0.03em] text-[#121412] sm:text-5xl">
                Five clear stages from question to verdict.
              </h2>
              <p className="mt-4 text-[15px] leading-[1.7] text-[#565c53]">
                A transparent, auditable workflow that keeps reasoning visible from the first
                prompt to the final structured report.
              </p>
            </Reveal>

            <div className="relative mt-14 grid gap-4 md:grid-cols-5">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute top-11 right-8 left-8 hidden h-px border-t border-dashed border-[#121412]/25 md:block"
              />
              {WORKFLOW_STEPS.map((step, index) => (
                <Reveal key={step.num} delayMs={index * 70}>
                  <div className="hover-lift relative flex h-full flex-col rounded-[22px] border border-[#121412]/10 bg-white/95 p-5 shadow-[0_8px_24px_rgba(18,20,18,0.04)]">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#15251c] font-mono text-[12px] font-medium text-[#b8f151]">
                      {step.num}
                    </div>
                    <h3 className="mt-4 font-sans text-[15.5px] font-semibold leading-snug text-[#121412]">
                      {step.title}
                    </h3>
                    <p className="mt-2 text-[13px] leading-[1.6] text-[#565c53]">
                      {step.description}
                    </p>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section className="bg-[#f6f4ee] py-16 md:py-24">
          <div className="mx-auto max-w-[1160px] px-5 sm:px-6">
            <Reveal>
              <div className="mb-10 flex flex-col gap-3 rounded-[20px] border border-[#121412]/10 bg-white px-6 py-5 text-[13.5px] text-[#4e544b] shadow-[0_4px_18px_rgba(18,20,18,0.03)] sm:flex-row sm:items-center sm:justify-between">
                <p className="leading-relaxed">
                  <span className="font-semibold text-[#121412]">Honest limitations:</span>{" "}
                  Cognify verifies citation existence against supplied sources, not real-world
                  truth. Always review assumptions and unresolved gaps before high-stakes
                  decisions.
                </p>
                <div className="flex shrink-0 flex-wrap gap-2">
                  <span className="rounded-full bg-[#f0ede6] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#3a3f38]">
                    Source-cited
                  </span>
                  <span className="rounded-full bg-[#f0ede6] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#3a3f38]">
                    Estimate
                  </span>
                  <span className="rounded-full bg-[#f0ede6] px-3 py-1 font-mono text-[10.5px] uppercase tracking-[0.06em] text-[#3a3f38]">
                    Unresolved
                  </span>
                </div>
              </div>
            </Reveal>

            <Reveal delayMs={60}>
              <div className="relative overflow-hidden rounded-[32px] bg-[#15251c] px-6 py-16 text-center text-white shadow-[0_28px_72px_rgba(21,37,28,0.22)] sm:px-12 md:py-20">
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute -bottom-24 left-1/2 h-[280px] w-[520px] -translate-x-1/2 rounded-full bg-[#b8f151]/20 blur-[90px]"
                />
                <div className="relative mx-auto max-w-2xl">
                  <h2 className="font-sans text-3xl font-semibold leading-[1.1] tracking-[-0.03em] text-white sm:text-5xl">
                    Your next important decision deserves better thinking.
                  </h2>
                  <p className="mx-auto mt-5 max-w-xl text-[15px] leading-[1.7] text-white/75">
                    Create your account to submit structured analyses, watch agent progress
                    live, and organize decision context inside your workspace.
                  </p>
                  <div className="mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
                    <Link
                      href="/analyses/new"
                      className="group inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#b8f151] px-8 py-3.5 text-[14.5px] font-semibold text-[#121412] shadow-[0_12px_30px_rgba(184,241,81,0.28)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#c5f66b] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#b8f151]/70 sm:w-auto"
                    >
                      Start Thinking Smarter
                      <ArrowRight
                        className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1"
                        strokeWidth={2}
                      />
                    </Link>
                    <Link
                      href="/login"
                      className="inline-flex w-full items-center justify-center rounded-full border border-white/20 px-7 py-3.5 text-[14.5px] font-medium text-white transition-all duration-200 hover:bg-white/10 sm:w-auto"
                    >
                      Log in
                    </Link>
                  </div>
                </div>
              </div>
            </Reveal>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#121412]/10 bg-[#f6f4ee] py-12">
        <div className="mx-auto flex max-w-[1160px] flex-col gap-6 px-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <Link
              href="/"
              className="inline-flex items-center gap-2.5 text-[14px] font-semibold uppercase tracking-[0.14em] text-[#121412]"
            >
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#15251c]">
                <span className="h-2 w-2 rotate-45 bg-[#b8f151]" />
              </span>
              Cognify
            </Link>
            <p className="mt-2 text-[13px] text-[#5c6259]">
              Think Deeper. Decide Smarter.
            </p>
          </div>
          <nav
            aria-label="Footer navigation"
            className="flex flex-wrap items-center gap-x-6 gap-y-2 text-[13px] font-medium text-[#4a4f48]"
          >
            <Link href="/dashboard" className="transition-colors hover:text-[#121412]">
              Dashboard
            </Link>
            <Link href="/analyses/new" className="transition-colors hover:text-[#121412]">
              New Decision
            </Link>
            <Link href="/history" className="transition-colors hover:text-[#121412]">
              History
            </Link>
            <Link href="/projects" className="transition-colors hover:text-[#121412]">
              Projects
            </Link>
            <Link href="/login" className="transition-colors hover:text-[#121412]">
              Log in
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
