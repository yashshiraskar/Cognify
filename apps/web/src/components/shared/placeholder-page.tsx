export function PlaceholderPage({
  title,
  subtitle,
  phaseNote,
}: {
  title: string;
  subtitle: string;
  phaseNote: string;
}) {
  return (
    <div className="mx-auto max-w-4xl space-y-8 overflow-x-hidden">
      <header className="border-b border-[#121412]/10 pb-6">
        <div className="inline-flex items-center gap-2 font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-[#5c6259]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#b08922]" aria-hidden="true" />
          Workspace Module
        </div>
        <h1 className="mt-2 font-sans text-3xl font-semibold uppercase leading-[1.04] tracking-[-0.03em] text-[#121412] sm:text-5xl">
          {title}
        </h1>
        <p className="mt-2.5 max-w-2xl text-[14.5px] leading-relaxed text-[#565c53]">
          {subtitle}
        </p>
      </header>

      <div className="rounded-[24px] border border-[#121412]/10 bg-white p-6 shadow-[0_8px_28px_rgba(18,20,18,0.04)] sm:p-8">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#b08922]/30 bg-[#fbf5e3] px-3 py-1 font-mono text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#7a5d14]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#b08922]" />
          Engineering Foundation Ready
        </span>
        <p className="mt-4 max-w-2xl text-[14px] leading-relaxed text-[#4e544b]">
          {phaseNote}
        </p>
      </div>
    </div>
  );
}
