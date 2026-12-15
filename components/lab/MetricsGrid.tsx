"use client";

import type { MetricSet } from "@/lib/lab/types";
import { NA, num, pct, signedPct, usd } from "@/lib/lab/format";

type Fmt = (x: number | null | undefined) => string;

const GROUPS: { title: string; items: { key: string; label: string; fmt: Fmt; tone?: "sign" | "dd"; help: string }[] }[] = [
  {
    title: "Return & risk (daily mark-to-market)",
    items: [
      { key: "total_return", label: "Total return", fmt: signedPct, tone: "sign", help: "E_T / E_0 − 1 on account equity." },
      { key: "cagr", label: "CAGR", fmt: signedPct, tone: "sign", help: "(E_T/E_0)^(252/N) − 1." },
      { key: "annualised_volatility", label: "Volatility", fmt: (x) => pct(x), help: "Sample stdev of daily equity returns × √252." },
      { key: "sharpe", label: "Sharpe", fmt: (x) => num(x), tone: "sign", help: "mean(r − rf/252) / stdev(r) × √252, using daily equity returns." },
      { key: "sortino", label: "Sortino", fmt: (x) => num(x), tone: "sign", help: "Downside deviation computed over all days, target = rf." },
      { key: "max_drawdown", label: "Max drawdown", fmt: (x) => pct(x), tone: "dd", help: "Largest peak-to-trough fall, initial equity included as a peak." },
      { key: "calmar", label: "Calmar", fmt: (x) => num(x), help: "CAGR / max drawdown." },
      { key: "var_95", label: "1-day VaR 95%", fmt: (x) => pct(x), help: "Historical 5% quantile of daily equity returns over all days, flat days included (so it is near zero for a mostly-flat strategy)." },
      { key: "cvar_95", label: "1-day CVaR 95%", fmt: (x) => pct(x), help: "Mean loss beyond the VaR quantile." },
    ],
  },
  {
    title: "Trades (net of costs)",
    items: [
      { key: "n_trades", label: "Closed trades", fmt: (x) => (x == null ? NA : String(x)), help: "One position at a time; overlapping signals skipped." },
      { key: "win_rate", label: "Win rate", fmt: (x) => pct(x, 1), help: "Share of trades with net P&L > 0." },
      { key: "profit_factor", label: "Profit factor", fmt: (x) => num(x), help: "Gross profit / gross loss. Undefined with no losing trades." },
      { key: "avg_trade_pnl_usd", label: "Avg trade", fmt: (x) => usd(x), tone: "sign", help: "Mean net P&L per trade." },
      { key: "avg_trade_bps", label: "Avg trade (bps)", fmt: (x) => num(x, 1), tone: "sign", help: "Net P&L / entry notional, in basis points." },
      { key: "avg_holding_bars", label: "Avg holding", fmt: (x) => (x == null ? NA : `${x.toFixed(1)} bars`), help: "Including entry and exit bars." },
      { key: "exposure", label: "Exposure", fmt: (x) => pct(x, 1), help: "Share of sessions with risk on at any time." },
      { key: "annual_turnover", label: "Turnover", fmt: (x) => (x == null ? NA : `${x.toFixed(1)}×/yr`), help: "Traded notional / mean equity, annualised." },
      { key: "total_costs_usd", label: "Commissions+fees", fmt: (x) => usd(x), help: "Excludes slippage, which is embedded in fill prices." },
    ],
  },
  {
    title: "Versus buy-and-hold (1× notional)",
    items: [
      { key: "benchmark_total_return", label: "B&H total return", fmt: signedPct, tone: "sign", help: "Close-to-close, notional = initial capital." },
      { key: "benchmark_sharpe", label: "B&H Sharpe", fmt: (x) => num(x), tone: "sign", help: "Same convention as the strategy." },
      { key: "benchmark_max_drawdown", label: "B&H max DD", fmt: (x) => pct(x), tone: "dd", help: "" },
      { key: "beta", label: "Beta", fmt: (x) => num(x), help: "OLS slope of daily strategy returns on benchmark returns." },
      { key: "alpha_annual", label: "Alpha (ann.)", fmt: signedPct, tone: "sign", help: "OLS intercept × 252. Not risk-adjusted for anything but beta." },
      { key: "information_ratio", label: "Information ratio", fmt: (x) => num(x), help: "Mean active return / tracking error (annualised)." },
    ],
  },
];

function toneClass(v: number | null | undefined, tone?: "sign" | "dd"): string {
  if (v == null) return "text-paper-dim";
  if (tone === "sign") return v > 0 ? "text-signal-sage" : v < 0 ? "text-signal-rust" : "text-paper";
  if (tone === "dd") return v > 0.2 ? "text-signal-rust" : v > 0.1 ? "text-signal-amber" : "text-paper";
  return "text-paper";
}

export function MetricsGrid({ metrics }: { metrics: MetricSet }) {
  const v = metrics.values;
  return (
    <div className="space-y-5">
      {metrics.warnings.length > 0 && (
        <ul className="space-y-1 rounded border border-signal-amber/40 bg-signal-amber/5 px-3 py-2 text-xs text-signal-amber">
          {metrics.warnings.map((w) => (
            <li key={w}>⚠ {w}</li>
          ))}
        </ul>
      )}
      {GROUPS.map((g) => (
        <section key={g.title} aria-label={g.title}>
          <h3 className="mb-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim" style={{ fontFamily: "var(--font-mono)" }}>
            {g.title}
          </h3>
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded border border-hairline bg-hairline sm:grid-cols-3 xl:grid-cols-5">
            {g.items.map((it) => {
              const val = v[it.key];
              const reason = metrics.undefined[it.key];
              return (
                <div key={it.key} className="bg-panel px-3 py-2.5" title={it.help}>
                  <dt className="text-[11px] text-paper-dim">{it.label}</dt>
                  <dd className={`font-mono-tab text-lg font-semibold ${toneClass(val, it.tone)}`}>{it.fmt(val)}</dd>
                  {val == null && reason && <dd className="text-[10px] leading-tight text-paper-dim/80">{reason}</dd>}
                </div>
              );
            })}
          </dl>
        </section>
      ))}
      <p className="text-[11px] text-paper-dim">
        Risk-free rate {pct(v.risk_free_annual ?? 0)} · {v.n_days ?? NA} daily returns. Undefined statistics are shown as
        &ldquo;n/a&rdquo; with the reason, never as a placeholder number. Hover a metric for its definition.
      </p>
    </div>
  );
}
