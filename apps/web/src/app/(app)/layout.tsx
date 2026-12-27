import Link from "next/link";
import {
  BarChart3,
  Clock,
  Folder,
  LayoutGrid,
  Plus,
  Settings,
} from "lucide-react";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { ApiHealthBadge } from "@/components/shared/api-health-badge";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutGrid },
  { href: "/analyses/new", label: "New Analysis", icon: Plus },
  { href: "/history", label: "History", icon: Clock },
  { href: "/projects", label: "Projects", icon: Folder },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export default function AppShellLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="grid min-h-screen md:grid-cols-[240px_minmax(0,1fr)]">
      <aside className="sticky top-0 flex h-screen flex-col border-r border-white/[0.075] bg-[#111111] px-4 py-6">
        <div className="px-2 pb-6">
          <BrandWordmark className="text-[18px]" />
        </div>
        <nav className="flex flex-col gap-1">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              className="flex items-center gap-2.5 rounded-[4px] px-2.5 py-2 text-[13px] text-muted transition-colors hover:bg-white/[0.05] hover:text-ivory"
            >
              <Icon className="h-4 w-4 opacity-80" strokeWidth={1.5} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="mt-auto border-t border-white/[0.075] pt-4">
          <ApiHealthBadge />
          <p className="mt-2 font-mono text-[10.5px] text-muted">
            No mock data loaded
          </p>
        </div>
      </aside>
      <main className="min-w-0 bg-canvas px-6 py-10 md:px-10">{children}</main>
    </div>
  );
}

