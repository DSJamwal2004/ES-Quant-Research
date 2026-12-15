"use client";

import type { DatasetSummary, ExperimentConfig } from "@/lib/lab/types";
import { DateField, NumberField, ProvenanceBadge, QualityBadge, Section, SelectField, Toggle } from "@/components/lab/fields";
import { usd } from "@/lib/lab/format";

interface Props {
  datasets: DatasetSummary[];
  datasetId: string;
  onDataset: (id: string) => void;
  config: ExperimentConfig;
  onConfig: (c: ExperimentConfig) => void;
  name: string;
  onName: (n: string) => void;
  running: boolean;
  onRun: () => void;
  onReset: () => void;
}

export function ConfigPanel(p: Props) {
  const c = p.config;
  const ds = p.datasets.find((d) => d.id === p.datasetId);
  const set = <K extends keyof ExperimentConfig>(k: K, v: ExperimentConfig[K]) => p.onConfig({ ...c, [k]: v });
  const st = (patch: Partial<ExperimentConfig["strategy"]>) => set("strategy", { ...c.strategy, ...patch });
  const sz = (patch: Partial<ExperimentConfig["sizing"]>) => set("sizing", { ...c.sizing, ...patch });
  const co = (patch: Partial<ExperimentConfig["costs"]>) => set("costs", { ...c.costs, ...patch });
  const mf = (patch: Partial<ExperimentConfig["meta_filter"]>) => set("meta_filter", { ...c.meta_filter, ...patch });
  const roundTurn = 2 * (c.costs.commission_per_side + c.costs.fees_per_side + c.costs.slippage_ticks_per_side * c.costs.tick_size * c.costs.point_value);
  const invalid = Object.values({ ...c.strategy, ...c.sizing, ...c.costs, ...c.meta_filter, cap: c.initial_capital })
    .some((v) => typeof v === "number" && !Number.isFinite(v));

  return (
    <form
      className="instrument-panel flex flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        p.onRun();
      }}
      aria-label="Experiment configuration"
    >
      <div className="border-b border-hairline px-4 py-3">
        <p className="font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim">Experiment</p>
        <div className="mt-2">
          <label htmlFor="exp-name" className="sr-only">Experiment name</label>
          <input
            id="exp-name"
            value={p.name}
            maxLength={120}
            onChange={(e) => p.onName(e.currentTarget.value)}
            placeholder="Name this run"
            className="w-full rounded border border-hairline bg-ink px-2.5 py-1.5 text-sm text-paper focus:border-signal-cyan focus:outline-none"
          />
        </div>
      </div>

      <div className="px-4">
        <Section title="Dataset">
          <div className="col-span-2">
            <SelectField
              label="Registered dataset"
              value={p.datasetId}
              options={p.datasets.map((d) => ({ value: d.id, label: `${d.name}` }))}
              onChange={p.onDataset}
            />
            {ds && (
              <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-paper-dim">
                <ProvenanceBadge provenance={ds.provenance} />
                <QualityBadge status={ds.quality_status} />
                <span className="font-mono-tab">
                  {ds.n_rows.toLocaleString()} bars · {ds.start_date} → {ds.end_date}
                </span>
              </div>
            )}
          </div>
          <DateField label="Trade from" value={c.start} min={ds?.start_date} max={ds?.end_date} onChange={(v) => set("start", v)} />
          <DateField label="Trade until" value={c.end} min={ds?.start_date} max={ds?.end_date} onChange={(v) => set("end", v)} />
          <p className="col-span-2 text-[11px] leading-snug text-paper-dim">
            Bars before &ldquo;Trade from&rdquo; are used only to warm up indicators (causal).
          </p>
        </Section>

        <Section title="Primary strategy · Donchian">
          <NumberField label="Channel lookback" hint="sessions" value={c.strategy.lookback} min={5} max={250} step={1} onChange={(v) => st({ lookback: v })} />
          <NumberField label="Max holding" hint="bars" value={c.strategy.horizon} min={1} max={120} step={1} onChange={(v) => st({ horizon: v })} />
          <NumberField label="Profit target" hint="× σ daily" value={c.strategy.profit_multiplier} min={0.25} max={10} step={0.25} onChange={(v) => st({ profit_multiplier: v })} />
          <NumberField label="Stop loss" hint="× σ daily" value={c.strategy.stop_multiplier} min={0.25} max={10} step={0.25} onChange={(v) => st({ stop_multiplier: v })} />
          <NumberField label="σ window" hint="sessions" value={c.strategy.vol_window} min={5} max={250} step={1} onChange={(v) => st({ vol_window: v })} />
          <NumberField label="σ floor" hint="% / day" value={c.strategy.min_daily_vol} scale={100} min={0} max={0.05} step={0.01} onChange={(v) => st({ min_daily_vol: v })} />
          <div className="col-span-2 flex flex-wrap gap-6 pt-1">
            <Toggle label="Long" checked={c.strategy.allow_long} onChange={(v) => st({ allow_long: v })} />
            <Toggle label="Short" checked={c.strategy.allow_short} onChange={(v) => st({ allow_short: v })} />
          </div>
        </Section>

        <Section title="Sizing & capital">
          <NumberField label="Initial capital" hint="USD" value={c.initial_capital} min={1000} step={1000} onChange={(v) => set("initial_capital", v)} />
          <SelectField
            label="Sizing mode"
            value={c.sizing.mode}
            options={[{ value: "vol_target", label: "Volatility target" }, { value: "fixed", label: "Fixed contracts" }]}
            onChange={(v) => sz({ mode: v })}
          />
          {c.sizing.mode === "vol_target" ? (
            <>
              <NumberField label="Target vol" hint="% annual" value={c.sizing.target_annual_vol} scale={100} min={0.01} max={1} step={0.5} onChange={(v) => sz({ target_annual_vol: v })} />
              <SelectField
                label="Size on"
                value={c.sizing.base}
                options={[{ value: "equity", label: "Current equity" }, { value: "initial", label: "Initial capital" }]}
                onChange={(v) => sz({ base: v })}
              />
              <NumberField label="Min contracts" value={c.sizing.min_contracts} min={0} max={50} step={1} onChange={(v) => sz({ min_contracts: v })} />
              <NumberField label="Max contracts" value={c.sizing.max_contracts} min={1} max={100} step={1} onChange={(v) => sz({ max_contracts: v })} />
            </>
          ) : (
            <NumberField label="Contracts" value={c.sizing.fixed_contracts} min={1} max={50} step={1} onChange={(v) => sz({ fixed_contracts: v })} />
          )}
          <NumberField label="Risk-free rate" hint="% annual" value={c.risk_free_annual} scale={100} min={-0.05} max={0.25} step={0.25} onChange={(v) => set("risk_free_annual", v)} />
        </Section>

        <Section title="Costs & slippage" defaultOpen={false} badge={<span className="font-mono-tab normal-case tracking-normal text-paper-dim/80">{usd(roundTurn, 2)} RT/contract</span>}>
          <NumberField label="Commission" hint="USD/side" value={c.costs.commission_per_side} min={0} step={0.05} onChange={(v) => co({ commission_per_side: v })} />
          <NumberField label="Exchange+NFA" hint="USD/side" value={c.costs.fees_per_side} min={0} step={0.05} onChange={(v) => co({ fees_per_side: v })} />
          <NumberField label="Slippage" hint="ticks/side" value={c.costs.slippage_ticks_per_side} min={0} max={50} step={0.25} onChange={(v) => co({ slippage_ticks_per_side: v })} />
          <NumberField label="Point value" hint="USD" value={c.costs.point_value} min={1} step={1} onChange={(v) => co({ point_value: v })} />
        </Section>

        <Section
          title="Meta-label filter · ML"
          defaultOpen={false}
          badge={c.meta_filter.enabled ? <span className="text-signal-sage">on</span> : <span className="text-paper-dim/70">off</span>}
        >
          <div className="col-span-2">
            <Toggle
              label="Walk-forward Random Forest filter"
              description="Expanding window; trains only on outcomes resolved before each refit."
              checked={c.meta_filter.enabled}
              onChange={(v) => mf({ enabled: v })}
            />
          </div>
          <NumberField label="Threshold τ" hint="P(success)" value={c.meta_filter.threshold} min={0} max={1} step={0.05} disabled={!c.meta_filter.enabled} onChange={(v) => mf({ threshold: v })} />
          <NumberField label="Refit every" hint="sessions" value={c.meta_filter.retrain_every} min={21} max={2520} step={21} disabled={!c.meta_filter.enabled} onChange={(v) => mf({ retrain_every: v })} />
          <NumberField label="Min train events" value={c.meta_filter.min_train_events} min={10} max={5000} step={5} disabled={!c.meta_filter.enabled} onChange={(v) => mf({ min_train_events: v })} />
          <SelectField
            label="Before first model"
            value={c.meta_filter.warmup_policy}
            options={[{ value: "take", label: "Take trades" }, { value: "skip", label: "Skip trades" }]}
            disabled={!c.meta_filter.enabled}
            onChange={(v) => mf({ warmup_policy: v })}
          />
          <NumberField label="Tree depth" value={c.meta_filter.max_depth} min={1} max={12} step={1} disabled={!c.meta_filter.enabled} onChange={(v) => mf({ max_depth: v })} />
          <NumberField label="Seed" value={c.meta_filter.random_state} min={0} step={1} disabled={!c.meta_filter.enabled} onChange={(v) => mf({ random_state: v })} />
        </Section>
      </div>

      <div className="mt-auto flex gap-2 border-t border-hairline p-4">
        <button
          type="submit"
          disabled={p.running || !p.datasetId || invalid || !p.name.trim()}
          className="flex-1 rounded bg-signal-cyan px-4 py-2 text-sm font-semibold text-ink transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {p.running ? "Running…" : "Run experiment"}
        </button>
        <button
          type="button"
          onClick={p.onReset}
          className="rounded border border-hairline px-3 py-2 text-sm text-paper-dim hover:text-paper"
        >
          Defaults
        </button>
      </div>
      {invalid && <p className="px-4 pb-3 text-xs text-signal-rust">Fill every numeric field before running.</p>}
    </form>
  );
}
