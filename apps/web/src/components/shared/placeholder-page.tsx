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
    <div className="max-w-4xl">
      <h1 className="font-serif text-4xl font-normal uppercase tracking-[-0.01em] text-ivory">
        {title}
      </h1>
      <p className="mt-2 text-[13px] text-muted">{subtitle}</p>
      <div className="mt-8 rounded-[8px] border border-white/10 bg-surface p-6">
        <div className="text-[11px] uppercase tracking-[0.1em] text-brass-ink">
          Engineering Foundation Ready
        </div>
        <p className="mt-2 text-[13px] leading-relaxed text-secondary">{phaseNote}</p>
      </div>
    </div>
  );
}

