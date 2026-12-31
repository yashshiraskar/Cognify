"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Menu, X } from "lucide-react";

const NAV_LINKS = [
  { href: "#product", label: "Product" },
  { href: "#how-it-works", label: "How it works" },
  { href: "#features", label: "Features" },
] as const;

export function LandingNav() {
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    function onScroll() {
      setScrolled(window.scrollY > 18);
    }
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [menuOpen]);

  return (
    <header className="fixed inset-x-0 top-0 z-50 px-4 pt-4 sm:px-6">
      <div
        className={`mx-auto flex max-w-[1160px] items-center justify-between gap-4 rounded-full border px-4 py-2.5 transition-all duration-300 sm:px-6 ${
          scrolled
            ? "border-[#121412]/12 bg-white/90 shadow-[0_14px_40px_rgba(18,20,18,0.1)] backdrop-blur-md"
            : "border-[#121412]/10 bg-white/75 shadow-[0_8px_28px_rgba(18,20,18,0.05)] backdrop-blur-md"
        }`}
      >
        <Link
          href="/"
          className="inline-flex items-center gap-2.5 whitespace-nowrap text-[15px] font-semibold tracking-[0.06em] text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30 rounded-full"
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-[#15251c]">
            <span className="h-2.5 w-2.5 rotate-45 bg-[#b8f151]" />
          </span>
          <span className="font-sans uppercase tracking-[0.14em]">Cognify</span>
        </Link>

        <nav aria-label="Landing navigation" className="hidden items-center gap-7 md:flex">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-[13.5px] font-medium text-[#4a4f48] transition-colors duration-200 hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30 rounded-md px-1 py-0.5"
            >
              {item.label}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-2.5 md:flex">
          <Link
            href="/login"
            className="rounded-full px-4 py-2 text-[13px] font-medium text-[#2c302b] transition-colors duration-200 hover:bg-[#121412]/[0.05] hover:text-[#121412] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30"
          >
            Log in
          </Link>
          <Link
            href="/signup"
            className="group inline-flex items-center gap-1.5 rounded-full bg-[#121412] px-4 py-2 text-[13px] font-medium text-[#f6f4ee] shadow-[0_6px_18px_rgba(18,20,18,0.16)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#15251c] hover:shadow-[0_10px_24px_rgba(18,20,18,0.22)] active:translate-y-0 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/40"
          >
            Get Started
            <ArrowRight
              className="h-3.5 w-3.5 text-[#b8f151] transition-transform duration-200 group-hover:translate-x-0.5"
              strokeWidth={2}
            />
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMenuOpen((open) => !open)}
          aria-expanded={menuOpen}
          aria-controls="landing-mobile-menu"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-[#121412]/12 bg-white text-[#121412] transition-colors hover:bg-[#f0ede6] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#121412]/30 md:hidden"
        >
          {menuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {menuOpen ? (
        <div
          id="landing-mobile-menu"
          className="mx-auto mt-2 max-w-[1160px] rounded-[24px] border border-[#121412]/10 bg-white/95 p-4 shadow-[0_18px_48px_rgba(18,20,18,0.14)] backdrop-blur-md md:hidden"
        >
          <nav aria-label="Mobile landing navigation" className="flex flex-col gap-1">
            {NAV_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="rounded-xl px-3.5 py-2.5 text-[14px] font-medium text-[#2c302b] transition-colors hover:bg-[#f2efe8] hover:text-[#121412]"
              >
                {item.label}
              </a>
            ))}
          </nav>
          <div className="mt-3 flex flex-col gap-2 border-t border-[#121412]/8 pt-3">
            <Link
              href="/login"
              onClick={() => setMenuOpen(false)}
              className="rounded-full border border-[#121412]/12 px-4 py-2.5 text-center text-[13.5px] font-medium text-[#121412] transition-colors hover:bg-[#f2efe8]"
            >
              Log in
            </Link>
            <Link
              href="/signup"
              onClick={() => setMenuOpen(false)}
              className="inline-flex items-center justify-center gap-1.5 rounded-full bg-[#121412] px-4 py-2.5 text-[13.5px] font-medium text-[#f6f4ee]"
            >
              Get Started
              <ArrowRight className="h-3.5 w-3.5 text-[#b8f151]" strokeWidth={2} />
            </Link>
          </div>
        </div>
      ) : null}
    </header>
  );
}
