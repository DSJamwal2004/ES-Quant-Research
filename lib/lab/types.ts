/** Types mirroring the Research API (src/api/app.py). */

export type Provenance = "real" | "synthetic" | "derived";
export type QualityStatus = "pass" | "warn" | "fail" | "unknown";

export interface DatasetSummary {
  id: string;
  name: string;
  instrument: string;
  frequency: string;
  provenance: Provenance;
  provider: string;
  license_note: string | null;
  adjustment: string;
  timezone: string;
  sha256: string;
  n_rows: number;
  start_date: string | null;
  end_date: string | null;
  quality_status: QualityStatus;
  description: string | null;
}

export interface QualityIssue {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  count: number;
  examples: string[];
}

export interface QualityReport {
  n_rows: number;
  start: string | null;
  end: string | null;
  status: QualityStatus;
  issues: QualityIssue[];
  yearly: { year: number; sessions: number; return: number | null; ann_vol: number | null; max_abs_move: number | null }[];
  summary: Record<string, number | null>;
}

export interface DatasetDetail extends DatasetSummary {
  quality: QualityReport | null;
}

export interface StrategyConfig {
  lookback: number;
  allow_long: boolean;
  allow_short: boolean;
  profit_multiplier: number;
  stop_multiplier: number;
  horizon: number;
  vol_window: number;
  min_daily_vol: number;
}

export interface SizingConfig {
  mode: "vol_target" | "fixed";
  target_annual_vol: number;
  fixed_contracts: number;
  min_contracts: number;
  max_contracts: number;
  base: "equity" | "initial";
}

export interface CostConfig {
  point_value: number;
  tick_size: number;
  commission_per_side: number;
  fees_per_side: number;
  slippage_ticks_per_side: number;
}

export interface MetaFilterConfig {
  enabled: boolean;
  threshold: number;
  retrain_every: number;
  min_train_events: number;
  warmup_policy: "take" | "skip";
  include_side_feature: boolean;
  n_estimators: number;
  max_depth: number;
  min_samples_leaf: number;
  random_state: number;
}

export interface ExperimentConfig {
  strategy: StrategyConfig;
  sizing: SizingConfig;
  costs: CostConfig;
  meta_filter: MetaFilterConfig;
  initial_capital: number;
  risk_free_annual: number;
  start: string | null;
  end: string | null;
}

export interface MetricSet {
  values: Record<string, number | null>;
  undefined: Record<string, string>;
  warnings: string[];
}

export interface Trade {
  signal_date: string;
  entry_date: string;
  exit_date: string;
  side: 1 | -1;
  contracts: number;
  entry_price: number;
  exit_price: number;
  target_price: number;
  stop_price: number;
  sigma_daily: number;
  exit_reason: string;
  holding_bars: number;
  gross_pnl_usd: number;
  costs_usd: number;
  net_pnl_usd: number;
  entry_notional_usd: number;
  meta_probability: number | null;
}

export interface EquitySeries {
  date: string[];
  equity: number[];
  benchmark: number[];
  drawdown: number[];
  benchmark_drawdown: number[];
  position: number[];
  close: number[];
}

export interface MLDiagnostics {
  enabled: boolean;
  n_scored?: number;
  n_candidates?: number;
  base_rate?: number;
  auc?: number | null;
  brier?: number;
  brier_base_rate?: number;
  brier_skill?: number | null;
  log_loss?: number | null;
  precision_at_threshold?: number | null;
  selected_fraction?: number;
  threshold?: number;
  features?: string[];
  calibration?: { bin: string; n: number; mean_pred: number; observed: number }[];
  refits?: { refit_date: string; n_train: number; positives: number; fitted: boolean; n_scored?: number; reason?: string }[];
  warning?: string;
  undefined?: Record<string, string>;
}

export interface ExperimentSummary {
  id: string;
  name: string;
  notes: string | null;
  dataset_id: string;
  dataset_sha256: string;
  dataset_provenance: Provenance;
  config: ExperimentConfig;
  engine_version: string;
  git_commit: string | null;
  library_versions: Record<string, string>;
  random_seed: number | null;
  status: "running" | "completed" | "failed";
  error: string | null;
  parent_id: string | null;
  created_at: string;
  duration_ms: number | null;
  headline?: Record<string, number | null> | null;
}

export interface Experiment extends ExperimentSummary {
  metrics?: MetricSet;
  diagnostics?: Record<string, unknown> & { exit_reasons?: Record<string, number> };
  ml?: MLDiagnostics | null;
  trades?: Trade[];
  equity?: EquitySeries;
  equity_downsampled?: boolean;
}

export interface CompareEntry {
  id: string;
  name: string;
  dataset_id: string;
  dataset_provenance: Provenance;
  config: ExperimentConfig;
  metrics: MetricSet | null;
  ml: MLDiagnostics | null;
  curve: { date: string[]; growth: number[] };
}
