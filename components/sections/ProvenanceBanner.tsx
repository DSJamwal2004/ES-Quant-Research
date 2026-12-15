import Link from "next/link";

/**
 * Site-wide data-provenance notice (audit finding C-1). The figures in the research
 * narrative were computed on a synthetic price series and synthetic macro/news inputs.
 * This banner must stay until the narrative is regenerated from licensed market data.
 */
export function ProvenanceBanner() {
  return (
    <aside
      role="note"
      aria-label="Data provenance notice"
      className="border-b border-signal-amber/40 bg-signal-amber/10"
    >
      <div className="mx-auto flex max-w-[var(--container-content)] flex-col gap-3 px-6 py-4 md:flex-row md:items-center md:justify-between md:px-10">
        <p className="text-sm leading-relaxed text-paper">
          <span className="mr-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-signal-amber">
            Data provenance
          </span>
          The 2009&ndash;2026 price, macro and news series behind every figure on this page are{" "}
          <strong className="font-semibold">synthetic</strong>. The project&rsquo;s own pipeline generated them,
          apart from 41 real sessions. This narrative documents the research <em>method</em>. It is not
          evidence about the real ES market.
        </p>
        <Link
          href="/lab"
          className="shrink-0 rounded border border-signal-amber/60 px-3 py-1.5 font-mono-tab text-xs uppercase tracking-[0.12em] text-signal-amber transition-colors hover:bg-signal-amber hover:text-ink"
        >
          Open Research Lab &rarr;
        </Link>
      </div>
    </aside>
  );
}
