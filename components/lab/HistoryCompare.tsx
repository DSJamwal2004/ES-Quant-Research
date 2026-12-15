"use client";

import { useMemo } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CompareEntry, ExperimentSummary } from "@/lib/lab/types";
import { NA, num, pct, signedPct, when } from "@/lib/lab/format";
import { ProvenanceBadge } from "@/components/lab/fields";

const PALETTE = ["#6fa8c9", "#6fae8c", "#c0a374", "#b8564a", "#a78bc9", "#e7e5dd"];

interface HistoryProps {
  items: ExperimentSummary[];
  activeId: string | null;
  selected: string[];
  busyId: string | null;
  onOpen: (id: string) => void;
  onToggleSelect: (id: string) => void;
  onRerun: (id: string) => void;
  onDelete: (id: string) => void;
  onLoadConfig: (e: ExperimentSummary) => void;
}

export function HistoryPanel(p: HistoryProps) {
  if (p.items.length === 0) {
    return <p className="py-6 text-center text-sm text-paper-dim">No experiments yet. Configure a run and press &ldquo;Run experiment&rdquo;.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[880px] text-sm">
        <thead className="text-[11px] uppercase tracking-wide text-paper-dim">
          <tr className="border-b border-hairline">
            <th className="w-8 px-2 py-2"><span className="sr-only">Compare</span></th>
            <th className="px-2 py-2 text-left">Experiment</th>
            <th className="px-2 py-2 text-left">Data</th>
            <th className="px-2 py-2 text-right">Return</th>
            <th className="px-2 py-2 text-right">Sharpe</th>
            <th className="px-2 py-2 text-right">Max DD</th>
            <th className="px-2 py-2 text-right">Trades</th>
            <th className="px-2 py-2 text-right">Actions</th>
          </tr>
        </thead>
        <tbody>
          {p.items.map((e) => {
            const h = e.headline ?? {};
            const active = e.id === p.activeId;
            return (
              <tr key={e.id} className={`border-b border-hairline/60 ${active ? "bg-panel-raised" : "hover:bg-panel-raised/40"}`}>
                <td className="px-2 py-2">
                  <input
                    type="checkbox"
                    aria-label={`Select ${e.name} for comparison`}
                    disabled={e.status !== "completed"}
                    checked={p.selected.includes(e.id)}
                    onChange={() => p.onToggleSelect(e.id)}
                    className="accent-[#6fa8c9]"
                  />
                </td>
                <td className="px-2 py-2">
                  <button className="text-left hover:text-signal-cyan" onClick={() => p.onOpen(e.id)} disabled={e.status !== "completed"}>
                    <span className="block font-medium">{e.name}</span>
                    <span className="block text-[11px] text-paper-dim">
                      {when(e.created_at)}
                      {e.config.meta_filter.enabled ? " · ML filter" : ""}
                      {e.parent_id ? " · re-run" : ""}
                    </span>
                    {e.status === "failed" && <span className="block text-[11px] text-signal-rust">failed: {e.error}</span>}
                  </button>
                </td>
                <td className="px-2 py-2">
                  <span className="block text-xs text-paper-dim">{e.dataset_id}</span>
                  <ProvenanceBadge provenance={e.dataset_provenance} />
                </td>
                <td className="px-2 py-2 text-right font-mono-tab">{signedPct(h.total_return)}</td>
                <td className="px-2 py-2 text-right font-mono-tab">{num(h.sharpe)}</td>
                <td className="px-2 py-2 text-right font-mono-tab">{pct(h.max_drawdown)}</td>
                <td className="px-2 py-2 text-right font-mono-tab">{h.n_trades ?? NA}</td>
                <td className="whitespace-nowrap px-2 py-2 text-right text-xs">
                  <button className="mr-2 text-paper-dim hover:text-paper" onClick={() => p.onLoadConfig(e)}>Load config</button>
                  <button className="mr-2 text-paper-dim hover:text-paper disabled:opacity-40" disabled={p.busyId === e.id || e.status !== "completed"} onClick={() => p.onRerun(e.id)}>
                    {p.busyId === e.id ? "…" : "Re-run"}
                  </button>
                  <button className="text-paper-dim hover:text-signal-rust" onClick={() => p.onDelete(e.id)}>Delete</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const ROWS: { key: string; label: string; fmt: (x: number | null | undefined) => string }[] = [
  { key: "total_return", label: "Total return", fmt: signedPct },
  { key: "cagr", label: "CAGR", fmt: signedPct },
  { key: "annualised_volatility", label: "Volatility", fmt: (x) => pct(x) },
  { key: "sharpe", label: "Sharpe", fmt: (x) => num(x) },
  { key: "sortino", label: "Sortino", fmt: (x) => num(x) },
  { key: "max_drawdown", label: "Max drawdown", fmt: (x) => pct(x) },
  { key: "n_trades", label: "Trades", fmt: (x) => (x == null ? NA : String(x)) },
  { key: "win_rate", label: "Win rate", fmt: (x) => pct(x, 1) },
  { key: "profit_factor", label: "Profit factor", fmt: (x) => num(x) },
  { key: "exposure", label: "Exposure", fmt: (x) => pct(x, 1) },
  { key: "beta", label: "Beta vs B&H", fmt: (x) => num(x) },
];

export function ComparePanel({ entries }: { entries: CompareEntry[] }) {
  const data = useMemo(() => {
    const map = new Map<string, Record<string, number | string>>();
    entries.forEach((e, k) => {
      e.curve.date.forEach((d, i) => {
        const row = map.get(d) ?? { d };
        row[`e${k}`] = e.curve.growth[i];
        map.set(d, row);
      });
    });
    return [...map.values()].sort((a, b) => String(a.d).localeCompare(String(b.d)));
  }, [entries]);
  const mixed = new Set(entries.map((e) => e.dataset_provenance)).size > 1;
  const diffKeys = useMemo(() => {
    if (entries.length < 2) return [];
    const flat = entries.map((e) => flatten(e.config as unknown as Record<string, unknown>));
    return Object.keys(flat[0]).filter((k) => flat.some((f) => JSON.stringify(f[k]) !== JSON.stringify(flat[0][k])));
  }, [entries]);

  return (
    <div className="space-y-5">
      {mixed && (
        <p className="rounded border border-signal-amber/40 bg-signal-amber/5 px-3 py-2 text-xs text-signal-amber">
          ⚠ You are comparing runs on datasets with different provenance. Do not treat a synthetic result as evidence for a real one.
        </p>
      )}
      <div className="h-[300px]" role="img" aria-label="Growth of 1 unit of capital for each selected experiment">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 8 }}>
            <CartesianGrid stroke="#2a2f3a" strokeDasharray="2 4" vertical={false} />
            <XAxis dataKey="d" stroke="#8f8d86" tick={{ fill: "#8f8d86", fontSize: 11 }} tickLine={false} tickFormatter={(d: string) => d.slice(0, 7)} minTickGap={48} />
            <YAxis stroke="#8f8d86" tick={{ fill: "#8f8d86", fontSize: 11 }} tickLine={false} width={48} domain={["auto", "auto"]} tickFormatter={(v: number) => `${v.toFixed(2)}×`} />
            <Tooltip contentStyle={{ background: "#1b202c", border: "1px solid #2a2f3a", fontSize: 12 }} formatter={(v) => `${Number(v).toFixed(3)}×`} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <ReferenceLine y={1} stroke="#8f8d86" strokeDasharray="3 3" />
            {entries.map((e, k) => (
              <Line key={e.id} dataKey={`e${k}`} name={e.name} stroke={PALETTE[k % PALETTE.length]} dot={false} strokeWidth={1.5} connectNulls isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-sm">
          <thead>
            <tr className="border-b border-hairline text-[11px] uppercase tracking-wide text-paper-dim">
              <th className="px-2 py-2 text-left">Metric</th>
              {entries.map((e, k) => (
                <th key={e.id} className="px-2 py-2 text-right" style={{ color: PALETTE[k % PALETTE.length] }}>{e.name}</th>
              ))}
            </tr>
          </thead>
          <tbody className="font-mono-tab">
            {ROWS.map((r) => (
              <tr key={r.key} className="border-b border-hairline/60">
                <td className="px-2 py-1.5 font-sans text-paper-dim">{r.label}</td>
                {entries.map((e) => (
                  <td key={e.id} className="px-2 py-1.5 text-right">{r.fmt(e.metrics?.values[r.key])}</td>
                ))}
              </tr>
            ))}
            <tr className="border-b border-hairline/60">
              <td className="px-2 py-1.5 font-sans text-paper-dim">OOS AUC (ML)</td>
              {entries.map((e) => (
                <td key={e.id} className="px-2 py-1.5 text-right">{e.ml?.enabled ? num(e.ml.auc ?? null, 3) : "filter off"}</td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      {diffKeys.length > 0 && (
        <div>
          <h4 className="mb-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim" style={{ fontFamily: "var(--font-mono)" }}>Configuration differences</h4>
          <table className="w-full text-xs">
            <tbody className="font-mono-tab">
              {diffKeys.map((k) => (
                <tr key={k} className="border-b border-hairline/60">
                  <td className="px-2 py-1 text-paper-dim">{k}</td>
                  {entries.map((e) => (
                    <td key={e.id} className="px-2 py-1 text-right">{JSON.stringify(flatten(e.config as unknown as Record<string, unknown>)[k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function flatten(o: Record<string, unknown>, prefix = ""): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(o)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) Object.assign(out, flatten(v as Record<string, unknown>, key));
    else out[key] = v;
  }
  return out;
}
