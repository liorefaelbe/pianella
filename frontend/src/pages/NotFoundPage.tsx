import { Link } from "react-router-dom";

import { GlassPanel } from "@/components/common/GlassPanel";

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-2xl">
      <GlassPanel eyebrow="404" title="That route fell off the timeline">
        <p className="text-base leading-7 text-slate-300">
          The page you requested does not exist in this project yet. Head back home to analyze a song or reopen a
          generated arrangement.
        </p>
        <Link
          to="/"
          className="mt-6 inline-flex rounded-full bg-white px-5 py-3 text-sm font-medium text-slate-950 transition hover:brightness-110"
        >
          Return home
        </Link>
      </GlassPanel>
    </div>
  );
}
