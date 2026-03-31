import type { PropsWithChildren } from "react";
import { Link, useLocation } from "react-router-dom";

import { cn } from "@/utils/cn";

export function AppShell({ children }: PropsWithChildren) {
  const location = useLocation();
  const isHomeRoute = location.pathname === "/";
  const isLessonRoute = /^\/songs\/[^/]+$/.test(location.pathname);
  const hideShellHeader = isHomeRoute || isLessonRoute;

  return (
    <div className="relative min-h-screen overflow-hidden bg-ink-950 font-body text-slate-100">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_16%_10%,_rgba(192,38,211,0.18),transparent_24%),radial-gradient(circle_at_84%_12%,_rgba(29,78,216,0.2),transparent_26%),radial-gradient(circle_at_50%_100%,_rgba(245,158,11,0.08),transparent_28%),linear-gradient(180deg,_#030510,_#091022_54%,_#061327_100%)]" />
      <div className="pointer-events-none fixed inset-0 bg-hero-grid bg-[size:72px_72px] opacity-[0.05]" />
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_center,_transparent_20%,rgba(5,8,22,0.82)_100%)]" />

      <div
        className={cn(
          "relative mx-auto flex min-h-screen flex-col",
          isLessonRoute
            ? "max-w-none px-3 pb-3 pt-2 sm:px-4 lg:px-6"
            : isHomeRoute
              ? "max-w-none px-0 pb-8 pt-0"
              : "max-w-[1600px] px-4 pb-10 pt-4 sm:px-6 lg:px-8"
        )}
      >
        {hideShellHeader ? null : (
          <header className="flex items-center justify-between py-6">
            <Link to="/" className="group flex items-center gap-4">
              <img
                src="/icon.png"
                alt="Pianella icon"
                className="h-24 w-24 object-contain drop-shadow-[0_18px_44px_rgba(0,0,0,0.38)] transition duration-300 group-hover:scale-[1.03] sm:h-28 sm:w-28 lg:h-32 lg:w-32"
              />
              <div>
                <h1 className="font-logo text-[2.95rem] font-black leading-none tracking-[0.015em] text-[#f6d27a] drop-shadow-[0_5px_14px_rgba(0,0,0,0.72)] transition group-hover:text-[#ffe2a0]">
                  Pianella
                </h1>
                <p className="mt-1 text-sm tracking-[0.24em] text-slate-400 uppercase">Piano Performance Studio</p>
              </div>
            </Link>

            <div className="hidden items-center gap-3 rounded-full border border-white/12 bg-[linear-gradient(180deg,rgba(255,255,255,0.07),rgba(255,255,255,0.03))] px-4 py-2 text-sm text-slate-300 shadow-[0_12px_40px_rgba(4,8,24,0.28)] backdrop-blur md:flex">
              <span className="inline-flex h-2.5 w-2.5 rounded-full bg-amber-300 shadow-[0_0_18px_rgba(252,211,77,0.85)]" />
              MIDI-first piano lessons with a YouTube beta fallback
            </div>
          </header>
        )}

        <main className="flex-1">{children}</main>
      </div>
    </div>
  );
}
