"use client";

import { useEffect, useState, type MouseEvent } from "react";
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

function SidebarBrand() {
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-2.5 whitespace-nowrap rounded-full text-[15px] font-semibold uppercase tracking-[0.14em] text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
    >
      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#15251c]">
        <span className="h-2.5 w-2.5 rotate-45 bg-[#b8f151]" />
      </span>
      Cognify
    </Link>
  );
}

function isRouteActive(pathname: string, href: string): boolean {
  if (href === "/dashboard") return pathname === "/dashboard";
  if (href === "/analyses/new") return pathname === "/analyses/new";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function NavList({
  pathname,
  pendingHref,
  onNavigate,
}: {
  pathname: string;
  pendingHref: string | null;
  onNavigate: (event: MouseEvent<HTMLAnchorElement>, href: string) => void;
}) {
  const effectivePath = pendingHref ?? pathname;
  return (
    <nav aria-label="Workspace navigation" className="flex flex-col gap-1">
      {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
        const active = isRouteActive(effectivePath, href);
        const isPending = pendingHref === href && !isRouteActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            prefetch
            onClick={(event) => onNavigate(event, href)}
            aria-current={isRouteActive(pathname, href) ? "page" : undefined}
            className={cn(
              "group flex items-center justify-between gap-2.5 rounded-xl px-3 py-2.5 text-[13.5px] font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25",
              active
                ? "bg-[#15251c] text-[#f6f4ee] shadow-[0_6px_18px_rgba(21,37,28,0.16)]"
                : "text-[#4a4f48] hover:bg-[#121412]/[0.05] hover:text-[#121412]"
            )}
          >
            <span className="flex items-center gap-2.5">
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0 transition-colors",
                  active ? "text-[#b8f151]" : "text-[#636960] group-hover:text-[#121412]"
                )}
                strokeWidth={1.75}
              />
              <span>{label}</span>
            </span>
            {active ? (
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full bg-[#b8f151]",
                  isPending && "animate-pulse"
                )}
                aria-hidden="true"
              />
            ) : null}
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
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);

  useEffect(() => {
    setDrawerOpen(false);
    setPendingHref(null);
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
      .getSession()
      .then(({ data }) => {
        if (active) setUserEmail(data.session?.user?.email ?? null);
      })
      .catch(() => {
        if (active) setUserEmail(null);
      });
    return () => {
      active = false;
    };
  }, []);

  function handleNavigate(event: MouseEvent<HTMLAnchorElement>, href: string) {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    if (!isRouteActive(pathname, href)) {
      setPendingHref(href);
    }
    setDrawerOpen(false);
  }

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
    <div className="mt-auto space-y-3 border-t border-[#121412]/10 pt-4">
      {userEmail ? (
        <div
          className="truncate px-1 font-mono text-[11px] text-[#4a4f48]"
          title={userEmail}
        >
          {userEmail}
        </div>
      ) : null}
      {signOutError ? (
        <div role="alert" className="px-1 text-[11px] text-[#9b2c3b]">
          {signOutError}
        </div>
      ) : null}
      {isSupabasePublicEnvConfigured() ? (
        <button
          type="button"
          onClick={handleSignOut}
          disabled={signingOut}
          className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-[13px] font-medium text-[#4a4f48] transition-colors hover:bg-[#121412]/[0.05] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25 disabled:opacity-50"
        >
          <LogOut className="h-4 w-4 shrink-0 text-[#636960]" strokeWidth={1.75} />
          <span>{signingOut ? "Signing out..." : "Sign out"}</span>
        </button>
      ) : null}
      <ApiHealthBadge variant="light" />
    </div>
  );

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#f6f4ee] text-[#121412] md:grid md:grid-cols-[248px_minmax(0,1fr)]">
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#121412]/10 bg-[#efece4]/95 px-4 py-3.5 backdrop-blur-md md:hidden">
        <SidebarBrand />
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          aria-label="Open navigation menu"
          aria-expanded={drawerOpen}
          aria-controls="mobile-nav-drawer"
          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#121412] transition-colors hover:bg-[#f6f4ee] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
        >
          <Menu className="h-4 w-4" strokeWidth={1.75} />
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
            className="absolute inset-0 bg-[#121412]/40 backdrop-blur-[2px]"
          />
          <aside
            id="mobile-nav-drawer"
            className="relative flex h-full w-[272px] max-w-[85vw] flex-col border-r border-[#121412]/10 bg-[#efece4] px-4 py-5 shadow-2xl"
          >
            <div className="flex items-center justify-between px-1 pb-6">
              <SidebarBrand />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation menu"
                className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#121412] transition-colors hover:bg-[#f6f4ee] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/25"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>
            <NavList
              pathname={pathname}
              pendingHref={pendingHref}
              onNavigate={handleNavigate}
            />
            {accountFooter}
          </aside>
        </div>
      ) : null}

      <aside className="sticky top-0 hidden h-screen flex-col border-r border-[#121412]/10 bg-[#efece4] px-4 py-6 md:flex">
        <div className="px-2 pb-7">
          <SidebarBrand />
        </div>
        <NavList
          pathname={pathname}
          pendingHref={pendingHref}
          onNavigate={handleNavigate}
        />
        {accountFooter}
      </aside>

      <main className="min-w-0 bg-[#f6f4ee] px-5 py-8 text-[#121412] sm:px-6 md:px-10 md:py-10">
        {children}
      </main>
    </div>
  );
}
