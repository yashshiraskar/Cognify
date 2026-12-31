import Link from "next/link";
import { ArrowLeft, Scale, Search, ShieldAlert } from "lucide-react";
import { AuthForm } from "@/features/auth/auth-form";

const PREVIEW_AGENTS = [
  {
    name: "Research Agent",
    tag: "Source-cited",
    icon: Search,
    tagClass: "bg-[#15251c]/8 text-[#15251c]",
  },
  {
    name: "Devil's Advocate",
    tag: "Challenged",
    icon: ShieldAlert,
    tagClass: "bg-[#b8f151]/65 text-[#121412]",
  },
  {
    name: "Judge & Verifier",
    tag: "Reviewed",
    icon: Scale,
    tagClass: "bg-[#15251c] text-[#b8f151]",
  },
] as const;

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; error?: string }>;
}) {
  const params = await searchParams;
  return (
    <div className="grid min-h-screen overflow-x-hidden bg-[#f6f4ee] text-[#121412] lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-[#121412]/10 bg-[#efece4] p-12 lg:flex xl:p-16">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-paper-grid opacity-70"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 -left-24 h-[340px] w-[340px] rounded-full bg-[#b8f151]/22 blur-[90px]"
        />

        <div className="relative z-10">
          <Link
            href="/"
            className="inline-flex items-center gap-2.5 whitespace-nowrap rounded-full text-[15px] font-semibold tracking-[0.06em] text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#15251c]">
              <span className="h-2.5 w-2.5 rotate-45 bg-[#b8f151]" />
            </span>
            <span className="font-sans uppercase tracking-[0.14em]">Cognify</span>
          </Link>
        </div>

        <div className="relative z-10 my-10 max-w-lg">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#121412]/10 bg-white/85 px-3.5 py-1.5 font-mono text-[10.5px] font-medium uppercase tracking-[0.12em] text-[#2f342d] shadow-[0_4px_14px_rgba(18,20,18,0.04)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#7ec418]" />
            Multi-Agent Workspace
          </div>

          <h2 className="mt-6 font-sans text-5xl font-semibold uppercase leading-[0.98] tracking-[-0.04em] text-[#121412] xl:text-[3.5rem]">
            THINK
            <br />
            <span className="relative inline-block">
              <em className="font-serif font-normal italic tracking-[-0.02em] text-[#15251c]">
                CLEARER.
              </em>
              <span
                aria-hidden="true"
                className="absolute inset-x-0 bottom-1 -z-10 h-3 rounded-full bg-[#b8f151]/80"
              />
            </span>
          </h2>

          <p className="mt-5 max-w-md text-[15px] leading-[1.7] text-[#4e544b]">
            Bring clarity to complex decisions with specialized AI agents that research,
            challenge, analyze and verify.
          </p>

          <div className="mt-10 rounded-[24px] border border-[#121412]/10 bg-white/90 p-5 shadow-[0_18px_46px_rgba(18,20,18,0.06)]">
            <div className="flex items-center justify-between gap-2 border-b border-[#121412]/8 pb-3">
              <span className="font-mono text-[10.5px] uppercase tracking-[0.1em] text-[#52584f]">
                Collaborative Review
              </span>
              <span className="rounded-full bg-[#f6f4ee] px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.06em] text-[#5c6259]">
                Preview
              </span>
            </div>
            <div className="mt-4 space-y-2.5">
              {PREVIEW_AGENTS.map((agent) => {
                const Icon = agent.icon;
                return (
                  <div
                    key={agent.name}
                    className="flex items-center justify-between gap-3 rounded-2xl bg-[#f6f4ee] px-3.5 py-2.5"
                  >
                    <span className="flex items-center gap-2.5 text-[13px] font-medium text-[#121412]">
                      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-white text-[#15251c] shadow-sm">
                        <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                      </span>
                      {agent.name}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-[0.06em] ${agent.tagClass}`}
                    >
                      {agent.tag}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        <div className="relative z-10 font-mono text-[11px] text-[#5c6259]">
          Protected by Supabase Auth
        </div>
      </aside>

      <main className="flex flex-col justify-center bg-[#f6f4ee] px-5 py-10 sm:px-8 lg:px-14 xl:px-20">
        <div className="mx-auto w-full max-w-[440px]">
          <div className="mb-8 flex items-center justify-between gap-3">
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-full text-[14px] font-semibold uppercase tracking-[0.14em] text-[#121412] lg:hidden"
            >
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#15251c]">
                <span className="h-2 w-2 rotate-45 bg-[#b8f151]" />
              </span>
              Cognify
            </Link>
            <Link
              href="/"
              className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#121412]/12 bg-white/85 px-3.5 py-1.5 text-[12.5px] font-medium text-[#3a3f38] shadow-[0_2px_10px_rgba(18,20,18,0.03)] transition-colors hover:border-[#121412]/25 hover:bg-white hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
            >
              <ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />
              Back to landing
            </Link>
          </div>

          <div className="rounded-[28px] border border-[#121412]/10 bg-white/95 p-7 shadow-[0_24px_64px_rgba(18,20,18,0.06)] sm:p-9">
            <AuthForm
              mode="login"
              variant="light"
              nextPath={params.next}
              callbackError={params.error}
            />
          </div>
        </div>
      </main>
    </div>
  );
}

