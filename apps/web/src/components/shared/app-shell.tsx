"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Clock,
  Folder,
  LayoutGrid,
  Menu,
  Plus,
  Settings,
  X,
} from "lucide-react";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { ApiHealthBadge } from "@/components/shared/api-health-badge";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutGrid },
  { href: "/analyses/new", label: "New Decision", icon: Plus },
  { href: "/history", label: "History", icon: Clock },
  { href: "/projects", label: "Projects", icon: Folder },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
] as const;

function isRouteActive(pathname: string, href: string): boolean {
  if (href === "/dashboard") return pathname === "/dashboard";
  if (href === "/analyses/new") return pathname === "/analyses/new";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function NavList({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <nav aria-label="Workspace navigation" className="flex flex-col gap-1">
      {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
        const active = isRouteActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-2.5 rounded-[4px] border px-2.5 py-2 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35",
              active
                ? "border-white/[0.1] bg-surface-elevated text-ivory"
                : "border-transparent text-muted hover:bg-white/[0.05] hover:text-ivory"
            )}
          >
            <Icon
              className={cn("h-4 w-4 shrink-0", active ? "text-ivory" : "opacity-80")}
              strokeWidth={1.5}
            />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!drawerOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setDrawerOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen]);

  return (
    <div className="min-h-screen overflow-x-hidden bg-canvas text-ivory md:grid md:grid-cols-[240px_minmax(0,1fr)]">
      {/* Mobile Header */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-white/[0.075] bg-[#111111]/95 px-4 py-3.5 backdrop-blur-md md:hidden">
        <BrandWordmark className="text-[17px]" />
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          aria-label="Open navigation menu"
          aria-expanded={drawerOpen}
          aria-controls="mobile-nav-drawer"
          className="inline-flex h-9 w-9 items-center justify-center rounded-[4px] border border-white/[0.12] bg-surface text-ivory transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
        >
          <Menu className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </header>

      {/* Mobile Slide-Over Drawer */}
      {drawerOpen ? (
        <div
          className="fixed inset-0 z-50 md:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Workspace navigation drawer"
        >
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setDrawerOpen(false)}
            className="absolute inset-0 bg-black/65 backdrop-blur-[2px]"
          />
          <aside
            id="mobile-nav-drawer"
            className="relative flex h-full w-[264px] max-w-[85vw] flex-col border-r border-white/[0.08] bg-[#111111] px-4 py-5 shadow-2xl"
          >
            <div className="flex items-center justify-between px-1 pb-6">
              <BrandWordmark className="text-[17px]" />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation menu"
                className="inline-flex h-8 w-8 items-center justify-center rounded-[4px] border border-white/[0.12] text-secondary transition-colors hover:bg-white/[0.06] hover:text-ivory focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <NavList pathname={pathname} onNavigate={() => setDrawerOpen(false)} />
            <div className="mt-auto border-t border-white/[0.075] pt-4">
              <ApiHealthBadge />
            </div>
          </aside>
        </div>
      ) : null}

      {/* Desktop Sidebar */}
      <aside className="sticky top-0 hidden h-screen flex-col border-r border-white/[0.075] bg-[#111111] px-4 py-6 md:flex">
        <div className="px-2 pb-6">
          <BrandWordmark className="text-[18px]" />
        </div>
        <NavList pathname={pathname} />
        <div className="mt-auto border-t border-white/[0.075] pt-4">
          <ApiHealthBadge />
        </div>
      </aside>

      {/* Main Content */}
      <main className="min-w-0 bg-canvas px-5 py-8 sm:px-6 md:px-10 md:py-10">
        {children}
      </main>
    </div>
  );
}
