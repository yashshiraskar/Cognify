import Link from "next/link";
import { cn } from "@/lib/utils";

export function BrandWordmark({
  href = "/",
  className,
}: {
  href?: string;
  className?: string;
}) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 font-serif text-xl font-normal uppercase tracking-[0.14em] text-ivory whitespace-nowrap",
        className
      )}
    >
      <span className="relative inline-block h-3.5 w-3.5 rotate-45 border border-white/45">
        <span className="absolute inset-[3px] bg-ivory" />
      </span>
      COGNIFY
    </Link>
  );
}

