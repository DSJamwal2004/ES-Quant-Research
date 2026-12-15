"use client";

import { Bar, BarChart, CartesianGrid, Cell, Line, ComposedChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DatasetDetail, Experiment, MLDiagnostics } from "@/lib/lab/types";
import { NA, num, pct, shortHash } from "@/lib/lab/format";
import { ProvenanceBadge, QualityBadge } from "@/components/lab/fields";

const axisProps = { stroke: "#8f8d86", tick: { fill: "#8f8d86", fontSize: 11 }, tickLine: false };
const tooltipStyle = {
  contentStyle: { background: "#1b202c", border: "1px solid #2a2f3a", borderRadius: 4, fontSize: 12 },
  labelStyle: { color: "#e7e5dd" },
};

export function QualityPanel({ ds }: { ds: DatasetDetail | null }) {
  if (!ds) return <p className="text-sm text-paper-dim">Select a dataset.</p>;
  const q = ds.quality;
  const sevCls = { error: "text-signal-rust", warning: "text-signal-amber", info: "text-signal-cyan" } as const;
  return (
    <div className="space-y-5">
      <div className="grid gap-3 text-sm sm:grid-cols-2">
        <dl className="space-y-1.5">
          <Row k="Provenance" v={<ProvenanceBadge provenance={ds.provenance} />} />
          <Row k="Provider" v={ds.provider} />
          <Row k="Adjustment" v={ds.adjustment} />
          <Row k="Timezone" v={ds.timezone} />
        </dl>
        <dl className="space-y-1.5">
          <Row k="Period" v={`${ds.start_date} → ${ds.end_date}`} />
          <Row k="Bars" v={ds.n_rows.toLocaleString()} />
          <Row k="SHA-256" v={<span title={ds.sha256}>{shortHash(ds.sha256, 16)}…</span>} />
          <Row k="Quality" v={<QualityBadge status={ds.quality_status} />} />
        </dl>
      </div>
      {ds.description && <p className="text-sm text-paper-dim">{ds.description}</p>}
      {ds.license_note && <p className="text-xs text-paper-dim">Licence: {ds.license_note}</p>}
      {q && (
        <>
          <ul className="space-y-2">
            {q.issues.length === 0 && <li className="text-sm text-signal-sage">No issues detected by the automated checks.</li>}
            {q.issues.map((i) => (
              <li key={i.code} className="rounded border border-hairline px-3 py-2">
                <p className="text-sm">
                  <span className={`mr-2 font-mono-tab text-[10px] uppercase tracking-[0.12em] ${sevCls[i.severity]}`}>{i.severity}</span>
                  <span className="font-mono-tab text-xs text-paper-dim">{i.code}</span>
                  {i.count > 0 && <span className="ml-2 font-mono-tab text-xs text-paper-dim">×{i.count}</span>}
                </p>
                <p className="mt-1 text-sm text-paper">{i.message}</p>
                {i.examples.length > 0 && (
                  <p className="mt-1 font-mono-tab text-xs text-paper-dim">{i.examples.join(" · ")}</p>
                )}
              </li>
            ))}
          </ul>
          {q.yearly.length > 1 && (
            <div>
              <h4 className="mb-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim" style={{ fontFamily: "var(--font-mono)" }}>
                Annualised volatility by year (extreme moves excluded)
              </h4>
              <div className="h-[200px]" role="img" aria-label="Annualised volatility by year">
                <ResponsiveContainer>
                  <BarChart data={q.yearly.map((y) => ({ year: String(y.year), vol: y.ann_vol }))} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                    <CartesianGrid stroke="#2a2f3a" strokeDasharray="2 4" vertical={false} />
                    <XAxis dataKey="year" {...axisProps} />
                    <YAxis {...axisProps} tickFormatter={(v: number) => pct(v, 0)} width={48} />
                    <Tooltip {...tooltipStyle} formatter={(v) => pct(Number(v), 1)} />
                    <Bar dataKey="vol" name="Ann. vol" fill="#6fa8c9" isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 border-b border-hairline/60 pb-1">
      <dt className="text-paper-dim">{k}</dt>
      <dd className="text-right font-mono-tab text-paper">{v}</dd>
    </div>
  );
}

export function MLPanel({ ml }: { ml: MLDiagnostics | null | undefined }) {
  if (!ml || !ml.enabled) {
    return (
      <p className="text-sm text-paper-dim">
        The meta-label filter was off for this run. Enable it under &ldquo;Meta-label filter · ML&rdquo; to train a walk-forward Random
        Forest that scores each breakout using only outcomes known at that time.
      </p>
    );
  }
  const cards: [string, string, string][] = [
    ["OOS AUC", num(ml.auc ?? null, 3), "0.5 = no ranking skill"],
    ["Brier skill", ml.brier_skill == null ? NA : num(ml.brier_skill, 3), "vs predicting the base rate"],
    ["Base rate", pct(ml.base_rate ?? null, 1), "share of candidates that hit the target"],
    ["Precision @ τ", pct(ml.precision_at_threshold ?? null, 1), `success rate of candidates with P ≥ ${ml.threshold}`],
    ["Selected", pct(ml.selected_fraction ?? null, 1), "share of scored candidates approved"],
    ["Scored", `${ml.n_scored ?? 0} / ${ml.n_candidates ?? 0}`, "candidates with a model available"],
  ];
  return (
    <div className="space-y-5">
      {ml.warning && <p className="rounded border border-signal-amber/40 bg-signal-amber/5 px-3 py-2 text-xs text-signal-amber">⚠ {ml.warning}</p>}
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded border border-hairline bg-hairline sm:grid-cols-3">
        {cards.map(([k, v, h]) => (
          <div key={k} className="bg-panel px-3 py-2.5">
            <dt className="text-[11px] text-paper-dim">{k}</dt>
            <dd className="font-mono-tab text-lg font-semibold text-paper">{v}</dd>
            <dd className="text-[10px] text-paper-dim/80">{h}</dd>
          </div>
        ))}
      </dl>
      {ml.calibration && ml.calibration.length > 0 && (
        <div>
          <h4 className="mb-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim" style={{ fontFamily: "var(--font-mono)" }}>
            Calibration: predicted vs observed success rate (out of sample)
          </h4>
          <div className="h-[220px]" role="img" aria-label="Calibration chart">
            <ResponsiveContainer>
              <ComposedChart data={ml.calibration} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                <CartesianGrid stroke="#2a2f3a" strokeDasharray="2 4" vertical={false} />
                <XAxis dataKey="bin" {...axisProps} />
                <YAxis {...axisProps} domain={[0, 1]} tickFormatter={(v: number) => pct(v, 0)} width={48} />
                <Tooltip {...tooltipStyle} formatter={(v) => pct(Number(v), 1)} />
                <Bar dataKey="observed" name="Observed" isAnimationActive={false}>
                  {ml.calibration.map((c) => (
                    <Cell key={c.bin} fill={c.n < 10 ? "#2a2f3a" : "#6fae8c"} />
                  ))}
                </Bar>
                <Line dataKey="mean_pred" name="Mean predicted" stroke="#c0a374" strokeWidth={2} isAnimationActive={false} />
                <ReferenceLine y={ml.base_rate} stroke="#8f8d86" strokeDasharray="3 3" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-1 text-[11px] text-paper-dim">Grey bars have fewer than 10 observations. Dashed line: base rate.</p>
        </div>
      )}
      {ml.refits && (
        <details>
          <summary className="cursor-pointer text-xs text-paper-dim hover:text-paper">Refit log ({ml.refits.length} refits)</summary>
          <div className="mt-2 max-h-56 overflow-auto rounded border border-hairline">
            <table className="w-full font-mono-tab text-xs">
              <thead className="sticky top-0 bg-panel-raised text-paper-dim">
                <tr><th className="px-2 py-1 text-left">Refit</th><th className="px-2 py-1 text-right">Train events</th><th className="px-2 py-1 text-right">Positives</th><th className="px-2 py-1 text-right">Scored</th><th className="px-2 py-1 text-left">Status</th></tr>
              </thead>
              <tbody>
                {ml.refits.map((r) => (
                  <tr key={r.refit_date} className="border-t border-hairline">
                    <td className="px-2 py-1">{r.refit_date}</td>
                    <td className="px-2 py-1 text-right">{r.n_train}</td>
                    <td className="px-2 py-1 text-right">{r.positives}</td>
                    <td className="px-2 py-1 text-right">{r.n_scored ?? "—"}</td>
                    <td className={`px-2 py-1 ${r.fitted ? "text-signal-sage" : "text-signal-amber"}`}>{r.fitted ? "fitted" : r.reason ?? "skipped"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
      <p className="text-[11px] leading-relaxed text-paper-dim">
        AUC and Brier measure how well the model <em>ranked</em> trades. Whether that ranking made money is answered only by the portfolio
        metrics. Compare against the same configuration with the filter off.
      </p>
    </div>
  );
}

export function ReproPanel({ exp }: { exp: Experiment }) {
  const d = exp.diagnostics ?? {};
  const reasons = (d.exit_reasons ?? {}) as Record<string, number>;
  const skip = ["signals", "skipped_in_position", "skipped_meta_filter", "skipped_side_disabled", "skipped_zero_size", "skipped_no_next_bar"];
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <dl className="space-y-1.5 text-sm">
        <Row k="Experiment" v={<span title={exp.id}>{shortHash(exp.id, 12)}</span>} />
        <Row k="Dataset" v={exp.dataset_id} />
        <Row k="Dataset SHA-256" v={<span title={exp.dataset_sha256}>{shortHash(exp.dataset_sha256, 16)}…</span>} />
        <Row k="Engine" v={exp.engine_version} />
        <Row k="Code version" v={exp.git_commit ? shortHash(exp.git_commit, 12) + (exp.git_commit.endsWith("+dirty") ? " +dirty" : "") : NA} />
        {Object.entries(exp.library_versions).map(([k, v]) => (
          <Row key={k} k={k} v={v} />
        ))}
        <Row k="Seed" v={String(exp.random_seed ?? NA)} />
        <Row k="Duration" v={exp.duration_ms != null ? `${exp.duration_ms} ms` : NA} />
        {exp.parent_id && <Row k="Re-run of" v={shortHash(exp.parent_id, 12)} />}
      </dl>
      <div className="space-y-4 text-sm">
        <dl className="space-y-1.5">
          {skip.map((k) => (
            <Row key={k} k={k.replaceAll("_", " ")} v={String((d as Record<string, unknown>)[k] ?? 0)} />
          ))}
        </dl>
        <dl className="space-y-1.5">
          {Object.entries(reasons).map(([k, v]) => (
            <Row key={k} k={`exit: ${k}`} v={String(v)} />
          ))}
        </dl>
        <details>
          <summary className="cursor-pointer text-xs text-paper-dim hover:text-paper">Full stored configuration (JSON)</summary>
          <pre className="mt-2 max-h-64 overflow-auto rounded border border-hairline bg-ink p-2 font-mono-tab text-[11px] text-paper-dim">
            {JSON.stringify(exp.config, null, 2)}
          </pre>
        </details>
      </div>
    </div>
  );
}
