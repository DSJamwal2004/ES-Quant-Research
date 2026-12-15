"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError, DEFAULT_CONFIG } from "@/lib/lab/api";
import type { CompareEntry, DatasetDetail, DatasetSummary, Experiment, ExperimentConfig, ExperimentSummary } from "@/lib/lab/types";
import { ConfigPanel } from "@/components/lab/ConfigPanel";
import { MetricsGrid } from "@/components/lab/MetricsGrid";
import { DrawdownChart, EquityChart, PriceTradesChart } from "@/components/lab/EquityCharts";
import { TradesTable } from "@/components/lab/TradesTable";
import { MLPanel, QualityPanel, ReproPanel } from "@/components/lab/InsightPanels";
import { ComparePanel, HistoryPanel } from "@/components/lab/HistoryCompare";
import { ProvenanceBadge } from "@/components/lab/fields";
import { when } from "@/lib/lab/format";

type Tab = "performance" | "trades" | "ml" | "data" | "repro";
const TABS: { id: Tab; label: string }[] = [
  { id: "performance", label: "Performance" },
  { id: "trades", label: "Trades" },
  { id: "ml", label: "ML filter" },
  { id: "data", label: "Data quality" },
  { id: "repro", label: "Reproducibility" },
];

const STORAGE_KEY = "esqr.lab.draft.v1";

export function Workspace() {
  const [apiState, setApiState] = useState<"loading" | "ok" | "down">("loading");
  const [apiError, setApiError] = useState<string>("");
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [datasetId, setDatasetId] = useState<string>("");
  const [dataset, setDataset] = useState<DatasetDetail | null>(null);
  const [config, setConfig] = useState<ExperimentConfig>(DEFAULT_CONFIG);
  const [name, setName] = useState("Donchian 20 · baseline");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string>("");
  const [exp, setExp] = useState<Experiment | null>(null);
  const [history, setHistory] = useState<ExperimentSummary[]>([]);
  const [tab, setTab] = useState<Tab>("performance");
  const [selected, setSelected] = useState<string[]>([]);
  const [compare, setCompare] = useState<CompareEntry[] | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const refreshHistory = useCallback(async () => {
    try {
      setHistory(await api.experiments());
    } catch {
      /* surfaced by health state */
    }
  }, []);

  // initial load: health, datasets, history, saved draft
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await api.health();
        const ds = await api.datasets();
        if (cancelled) return;
        setDatasets(ds);
        let draft: { datasetId?: string; config?: ExperimentConfig; name?: string } = {};
        try {
          draft = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
        } catch {
          draft = {};
        }
        const preferred = ds.find((d) => d.id === draft.datasetId) ?? ds.find((d) => d.n_rows > 500) ?? ds[0];
        if (preferred) setDatasetId(preferred.id);
        if (draft.config) setConfig({ ...DEFAULT_CONFIG, ...draft.config });
        if (draft.name) setName(draft.name);
        setApiState("ok");
        const h = await api.experiments();
        if (cancelled) return;
        setHistory(h);
        const last = h.find((e) => e.status === "completed");
        if (last) setExp(await api.experiment(last.id));
      } catch (e) {
        if (cancelled) return;
        setApiState("down");
        setApiError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // persist the draft configuration locally
  useEffect(() => {
    if (apiState !== "ok") return;
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ datasetId, config, name }));
  }, [datasetId, config, name, apiState]);

  useEffect(() => {
    if (!datasetId) return;
    let cancelled = false;
    api.dataset(datasetId).then((d) => !cancelled && setDataset(d)).catch(() => !cancelled && setDataset(null));
    return () => {
      cancelled = true;
    };
  }, [datasetId]);

  const run = async () => {
    setRunning(true);
    setRunError("");
    try {
      const e = await api.run({ dataset_id: datasetId, name: name.trim(), config });
      setExp(e);
      setTab("performance");
      await refreshHistory();
    } catch (e) {
      setRunError(e instanceof ApiError ? e.message : String(e));
      await refreshHistory();
    } finally {
      setRunning(false);
    }
  };

  const open = async (id: string) => {
    try {
      setExp(await api.experiment(id));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setRunError(String(e));
    }
  };

  const rerun = async (id: string) => {
    setBusyId(id);
    try {
      setExp(await api.rerun(id));
      await refreshHistory();
    } catch (e) {
      setRunError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (id: string) => {
    if (!window.confirm("Delete this experiment and its stored results? This cannot be undone.")) return;
    try {
      await api.remove(id);
      setSelected((s) => s.filter((x) => x !== id));
      if (exp?.id === id) setExp(null);
      await refreshHistory();
    } catch (e) {
      setRunError(String(e));
    }
  };

  const runCompare = async () => {
    try {
      const r = await api.compare(selected);
      setCompare(r.experiments);
    } catch (e) {
      setRunError(String(e));
    }
  };

  if (apiState === "down") {
    return (
      <Shell>
        <div className="instrument-panel mx-auto mt-16 max-w-xl p-6">
          <h2 className="text-2xl">Research engine offline</h2>
          <p className="mt-3 text-sm text-paper-dim">The workspace needs the Python research API. Start it from the project root:</p>
          <pre className="mt-3 overflow-x-auto rounded border border-hairline bg-ink p-3 font-mono-tab text-xs">
            .venv\Scripts\uvicorn src.api.app:app --port 8000
          </pre>
          <p className="mt-3 text-xs text-paper-dim">Details: {apiError}</p>
          <button onClick={() => window.location.reload()} className="mt-4 rounded bg-signal-cyan px-4 py-2 text-sm font-semibold text-ink">
            Retry
          </button>
        </div>
      </Shell>
    );
  }

  const ds = datasets.find((d) => d.id === datasetId);

  return (
    <Shell>
      <div className="grid gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className="lg:sticky lg:top-4 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto">
          {apiState === "loading" ? (
            <div className="instrument-panel h-96 animate-pulse" aria-busy="true" aria-label="Loading datasets" />
          ) : (
            <ConfigPanel
              datasets={datasets}
              datasetId={datasetId}
              onDataset={(id) => {
                setDatasetId(id);
                setConfig((c) => ({ ...c, start: null, end: null }));
              }}
              config={config}
              onConfig={setConfig}
              name={name}
              onName={setName}
              running={running}
              onRun={run}
              onReset={() => setConfig(DEFAULT_CONFIG)}
            />
          )}
        </div>

        <div className="min-w-0 space-y-6">
          {ds?.provenance === "synthetic" && (
            <div role="note" className="rounded border border-signal-amber/50 bg-signal-amber/10 px-4 py-3 text-sm">
              <span className="mr-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-signal-amber">Synthetic data</span>
              This dataset was generated by the project&rsquo;s own pipeline and fails the data-quality checks. Use it to explore the engine.
              Nothing it produces is evidence about real ES futures. Import a licensed history to research the market (see README).
            </div>
          )}
          {runError && (
            <div role="alert" className="rounded border border-signal-rust/60 bg-signal-rust/10 px-4 py-3 text-sm text-paper">
              <span className="mr-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-signal-rust">Run failed</span>
              {runError}
            </div>
          )}

          <section className="instrument-panel" aria-busy={running}>
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-4 py-3">
              <div className="min-w-0">
                <p className="font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim">Result</p>
                <h2 className="truncate text-xl">{exp ? exp.name : "No experiment selected"}</h2>
                {exp && (
                  <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-paper-dim">
                    <ProvenanceBadge provenance={exp.dataset_provenance} />
                    <span>{exp.dataset_id}</span>
                    <span>·</span>
                    <span>{exp.equity?.date[0]} → {exp.equity?.date[exp.equity.date.length - 1]}</span>
                    <span>·</span>
                    <span>{when(exp.created_at)}</span>
                  </p>
                )}
              </div>
              {exp && (
                <div className="flex gap-2 text-xs">
                  <a className="rounded border border-hairline px-3 py-1.5 text-paper-dim hover:text-paper" href={api.equityCsvUrl(exp.id)} download>
                    Equity CSV
                  </a>
                  <button className="rounded border border-hairline px-3 py-1.5 text-paper-dim hover:text-paper" onClick={() => rerun(exp.id)} disabled={busyId === exp.id}>
                    {busyId === exp.id ? "Re-running…" : "Re-run"}
                  </button>
                </div>
              )}
            </div>
            <div role="tablist" aria-label="Result views" className="flex overflow-x-auto border-b border-hairline px-2">
              {TABS.map((t) => (
                <button
                  key={t.id}
                  role="tab"
                  aria-selected={tab === t.id}
                  onClick={() => setTab(t.id)}
                  className={`whitespace-nowrap border-b-2 px-3 py-2.5 text-sm transition-colors ${
                    tab === t.id ? "border-signal-cyan text-paper" : "border-transparent text-paper-dim hover:text-paper"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
            <div role="tabpanel" className="relative p-4">
              {running && (
                <div className="absolute inset-0 z-10 flex items-center justify-center bg-panel/80 backdrop-blur-[1px]">
                  <div className="flex items-center gap-3 text-sm text-paper-dim">
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-signal-cyan border-t-transparent" aria-hidden="true" />
                    Running backtest{config.meta_filter.enabled ? " and walk-forward model refits" : ""}…
                  </div>
                </div>
              )}
              {tab === "data" ? (
                <QualityPanel ds={dataset} />
              ) : !exp ? (
                <p className="py-16 text-center text-sm text-paper-dim">Configure an experiment on the left and run it. Results, trades and diagnostics appear here and are stored for reproduction.</p>
              ) : tab === "performance" ? (
                <div className="space-y-6">
                  {exp.equity && <EquityChart eq={exp.equity} />}
                  {exp.equity && <DrawdownChart eq={exp.equity} />}
                  {exp.metrics && <MetricsGrid metrics={exp.metrics} />}
                  {exp.equity && exp.trades && (
                    <div>
                      <h3 className="mb-2 font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim" style={{ fontFamily: "var(--font-mono)" }}>Price and entries</h3>
                      <PriceTradesChart eq={exp.equity} trades={exp.trades} />
                    </div>
                  )}
                  {exp.equity_downsampled && <p className="text-[11px] text-paper-dim">Charts are downsampled for display. Metrics and CSV exports use every session.</p>}
                </div>
              ) : tab === "trades" ? (
                <TradesTable trades={exp.trades ?? []} csvUrl={api.tradesCsvUrl(exp.id)} />
              ) : tab === "ml" ? (
                <MLPanel ml={exp.ml} />
              ) : (
                <ReproPanel exp={exp} />
              )}
            </div>
          </section>

          <section className="instrument-panel">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-4 py-3">
              <div>
                <p className="font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim">Experiment registry</p>
                <h2 className="text-xl">History &amp; comparison</h2>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span className="text-paper-dim">{selected.length} selected (max 6)</span>
                <button
                  onClick={runCompare}
                  disabled={selected.length < 2}
                  className="rounded bg-signal-cyan px-3 py-1.5 font-semibold text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Compare
                </button>
                {compare && (
                  <button onClick={() => setCompare(null)} className="rounded border border-hairline px-3 py-1.5 text-paper-dim hover:text-paper">
                    Close comparison
                  </button>
                )}
              </div>
            </div>
            <div className="space-y-6 p-4">
              {compare && <ComparePanel entries={compare} />}
              <HistoryPanel
                items={history}
                activeId={exp?.id ?? null}
                selected={selected}
                busyId={busyId}
                onOpen={open}
                onRerun={rerun}
                onDelete={remove}
                onToggleSelect={(id) =>
                  setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= 6 ? s : [...s, id]))
                }
                onLoadConfig={(e) => {
                  setConfig({ ...DEFAULT_CONFIG, ...e.config });
                  if (datasets.some((d) => d.id === e.dataset_id)) setDatasetId(e.dataset_id);
                  setName(`${e.name} · variant`);
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
              />
            </div>
          </section>
        </div>
      </div>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh">
      <header className="border-b border-hairline bg-ink/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-4 px-4 py-3 md:px-6">
          <div className="flex items-baseline gap-3">
            <Link href="/" className="text-lg hover:text-signal-cyan" style={{ fontFamily: "var(--font-display)" }}>
              ES-Quant-Research
            </Link>
            <span className="font-mono-tab text-[11px] uppercase tracking-[0.14em] text-signal-sage">Research Lab</span>
          </div>
          <nav aria-label="Primary" className="flex gap-4 text-sm text-paper-dim">
            <Link href="/" className="hover:text-paper">Research narrative</Link>
          </nav>
        </div>
      </header>
      <div className="mx-auto max-w-[1600px] px-4 py-6 md:px-6">{children}</div>
    </div>
  );
}
