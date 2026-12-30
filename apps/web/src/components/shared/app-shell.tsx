"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Clock,
  Folder,
  LayoutGrid,
  LogOut,
  Menu,
  Plus,
  Settings,
  X,
} from "lucide-react";
import { BrandWordmark } from "@/components/shared/brand-wordmark";
import { ApiHealthBadge } from "@/components/shared/api-health-badge";
import {
  createSupabaseBrowserClient,
  isSupabasePublicEnvConfigured,
} from "@/lib/supabase/client";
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
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);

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

  useEffect(() => {
    if (!isSupabasePublicEnvConfigured()) return;
    let active = true;
    const supabase = createSupabaseBrowserClient();
    supabase.auth
      .getUser()
      .then(({ data }) => {
        if (active) setUserEmail(data.user?.email ?? null);
      })
      .catch(() => {
        if (active) setUserEmail(null);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSignOut() {
    if (signingOut || !isSupabasePublicEnvConfigured()) return;
    setSigningOut(true);
    setSignOutError(null);
    try {
      const supabase = createSupabaseBrowserClient();
      const { error } = await supabase.auth.signOut();
      if (error) {
        setSignOutError("Sign-out failed. Please try again.");
        return;
      }
      setUserEmail(null);
      setDrawerOpen(false);
      router.replace("/login");
      router.refresh();
    } catch {
      setSignOutError("Sign-out failed. Please try again.");
    } finally {
      setSigningOut(false);
    }
  }

  const accountFooter = (
    <div className="mt-auto space-y-3 border-t border-white/[0.075] pt-4">
      {userEmail ? (
        <div className="truncate px-1 font-mono text-[11px] text-secondary" title={userEmail}>
          {userEmail}
        </div>
      ) : null}
      {signOutError ? (
        <div role="alert" className="px-1 text-[11px] text-rose-300">
          {signOutError}
        </div>
      ) : null}
      {isSupabasePublicEnvConfigured() ? (
        <button
          type="button"
          onClick={handleSignOut}
          disabled={signingOut}
          className="flex w-full items-center gap-2.5 rounded-[4px] border border-transparent px-2.5 py-2 text-[13px] text-muted transition-colors hover:bg-white/[0.05] hover:text-ivory disabled:opacity-50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-white/35"
        >
          <LogOut className="h-4 w-4 shrink-0 opacity-80" strokeWidth={1.5} />
          <span>{signingOut ? "Signing out..." : "Sign out"}</span>
        </button>
      ) : null}
      <ApiHealthBadge />
    </div>
  );

  return (
    <div className="min-h-screen overflow-x-hidden bg-canvas text-ivory md:grid md:grid-cols-[240px_minmax(0,1fr)]">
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
            {accountFooter}
          </aside>
        </div>
      ) : null}

      <aside className="sticky top-0 hidden h-screen flex-col border-r border-white/[0.075] bg-[#111111] px-4 py-6 md:flex">
        <div className="px-2 pb-6">
          <BrandWordmark className="text-[18px]" />
        </div>
        <NavList pathname={pathname} />
        {accountFooter}
      </aside>

      <main className="min-w-0 bg-canvas px-5 py-8 sm:px-6 md:px-10 md:py-10">
        {children}
      </main>
    </div>
  );
}
