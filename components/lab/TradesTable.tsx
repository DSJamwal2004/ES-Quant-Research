"use client";

import { useMemo, useState } from "react";
import type { Trade } from "@/lib/lab/types";
import { num, usd } from "@/lib/lab/format";

type Key = keyof Trade;
const COLS: { key: Key; label: string; align?: "right"; render?: (t: Trade) => string }[] = [
  { key: "signal_date", label: "Signal" },
  { key: "entry_date", label: "Entry" },
  { key: "exit_date", label: "Exit" },
  { key: "side", label: "Side", render: (t) => (t.side === 1 ? "LONG" : "SHORT") },
  { key: "contracts", label: "Qty", align: "right" },
  { key: "entry_price", label: "Entry px", align: "right", render: (t) => num(t.entry_price, 2) },
  { key: "exit_price", label: "Exit px", align: "right", render: (t) => num(t.exit_price, 2) },
  { key: "exit_reason", label: "Exit reason" },
  { key: "holding_bars", label: "Bars", align: "right" },
  { key: "costs_usd", label: "Costs", align: "right", render: (t) => usd(t.costs_usd, 2) },
  { key: "net_pnl_usd", label: "Net P&L", align: "right", render: (t) => usd(t.net_pnl_usd, 0) },
  { key: "meta_probability", label: "P(success)", align: "right", render: (t) => (t.meta_probability == null ? "—" : num(t.meta_probability, 3)) },
];

const PAGE = 25;

export function TradesTable({ trades, csvUrl }: { trades: Trade[]; csvUrl: string }) {
  const [sort, setSort] = useState<{ key: Key; dir: 1 | -1 }>({ key: "entry_date", dir: 1 });
  const [page, setPage] = useState(0);
  const [side, setSide] = useState<"all" | "long" | "short">("all");

  const rows = useMemo(() => {
    const f = trades.filter((t) => side === "all" || (side === "long" ? t.side === 1 : t.side === -1));
    return [...f].sort((a, b) => {
      const x = a[sort.key] ?? -Infinity;
      const y = b[sort.key] ?? -Infinity;
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
    });
  }, [trades, sort, side]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const view = rows.slice(page * PAGE, page * PAGE + PAGE);

  if (trades.length === 0) {
    return <p className="py-8 text-center text-sm text-paper-dim">No trades in this window.</p>;
  }

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div role="radiogroup" aria-label="Filter by side" className="flex overflow-hidden rounded border border-hairline text-xs">
          {(["all", "long", "short"] as const).map((s) => (
            <button
              key={s}
              role="radio"
              aria-checked={side === s}
              onClick={() => {
                setSide(s);
                setPage(0);
              }}
              className={`px-3 py-1.5 uppercase tracking-wide ${side === s ? "bg-panel-raised text-paper" : "text-paper-dim hover:text-paper"}`}
            >
              {s}
            </button>
          ))}
        </div>
        <a href={csvUrl} className="rounded border border-hairline px-3 py-1.5 text-xs text-paper-dim hover:text-paper" download>
          Export trades CSV
        </a>
      </div>
      <div className="overflow-x-auto rounded border border-hairline">
        <table className="w-full min-w-[960px] text-sm">
          <thead className="bg-panel-raised text-[11px] uppercase tracking-wide text-paper-dim">
            <tr>
              {COLS.map((c) => (
                <th key={c.key} scope="col" className={`px-3 py-2 ${c.align === "right" ? "text-right" : "text-left"}`}
                    aria-sort={sort.key === c.key ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
                  <button
                    className="uppercase tracking-wide hover:text-paper"
                    onClick={() => setSort((s) => ({ key: c.key, dir: s.key === c.key ? (s.dir === 1 ? -1 : 1) : 1 }))}
                  >
                    {c.label}
                    {sort.key === c.key ? (sort.dir === 1 ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="font-mono-tab">
            {view.map((t) => (
              <tr key={`${t.entry_date}-${t.side}`} className="border-t border-hairline hover:bg-panel-raised/50">
                {COLS.map((c) => {
                  const text = c.render ? c.render(t) : String(t[c.key]);
                  const pnl = c.key === "net_pnl_usd" ? (t.net_pnl_usd > 0 ? "text-signal-sage" : "text-signal-rust") : "";
                  const sideCls = c.key === "side" ? (t.side === 1 ? "text-signal-sage" : "text-signal-rust") : "";
                  return (
                    <td key={c.key} className={`whitespace-nowrap px-3 py-1.5 ${c.align === "right" ? "text-right" : ""} ${pnl} ${sideCls}`}>
                      {text}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex items-center justify-between text-xs text-paper-dim">
        <span>
          {rows.length} trades · page {page + 1} / {pages}
        </span>
        <div className="flex gap-2">
          <button disabled={page === 0} onClick={() => setPage((p) => p - 1)} className="rounded border border-hairline px-2 py-1 disabled:opacity-30">
            ← Prev
          </button>
          <button disabled={page >= pages - 1} onClick={() => setPage((p) => p + 1)} className="rounded border border-hairline px-2 py-1 disabled:opacity-30">
            Next →
          </button>
        </div>
      </div>
    </div>
  );
}
