/**
 * lib/types.ts
 * ---------------------------------------------------------------------------
 * Type definitions mirroring the frozen research artifacts EXACTLY.
 *
 * These types are derived by inspecting the real JSON files under
 * app/api/data/ (identical copies live in artifacts/). Nothing here is
 * invented: every field name below appears verbatim in the source data.
 *
 * A single `PerformanceMetrics` shape recurs across strategy, holdout,
 * validation, stress-test and friction artifacts, so it is defined once
 * and reused.
 */

/** The standard backtest performance block. Appears in nearly every artifact. */
export interface PerformanceMetrics {
  total_trades: number;
  trades_taken: number;
  filter_rate: number;
  win_rate: number;
  profit_factor: number;
  cumulative_return: number;
  annualized_return: number;
  annualized_volatility: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  max_drawdown: number;
  calmar_ratio: number;
  avg_trade_return_bps: number;
  total_cost_drag_bps: number;
}

/** A [low, high] 95% confidence interval tuple. */
export type ConfidenceInterval = [number, number];

// ---------------------------------------------------------------------------
// /api/overview  <-  overview.json
// ---------------------------------------------------------------------------
export interface OverviewData {
  project_name: string;
  market: string;
  protocol_version: string;
  status: string;
  authoritative_verdict: {
    category: string;
    summary: string;
    lifecycle_performance_2020_2026: {
      total_trades: number;
      win_rate: number;
      cumulative_return: number;
      sharpe_ratio: number;
      max_drawdown: number;
      profit_factor: number;
    };
  };
  system_summary: {
    primary_strategy: string;
    meta_model: string;
    features: string;
    decision_threshold: number;
    risk_sizing: string;
    transaction_costs: string;
  };
  partitions: {
    train: string;
    development: string;
    validation: string;
    final_holdout: string;
  };
}

// ---------------------------------------------------------------------------
// /api/research-history  <-  research_history.json
// ---------------------------------------------------------------------------
export interface ResearchHistoryData {
  stages: Array<{
    stage: string;
    title: string;
    milestone: string;
    /** Optional disambiguation for a milestone figure that a later stage superseded
     *  (e.g. a pre-sizing interim result vs. the final frozen system's figure).
     *  The milestone text itself is never edited — this is additive context only. */
    provenance_note?: string;
  }>;
}

// ---------------------------------------------------------------------------
// /api/strategy  <-  strategy_results.json
// Keys observed: lookback_15d | lookback_20d | lookback_25d | lookback_30d
// ---------------------------------------------------------------------------
export interface LookbackResult {
  trades: number;
  performance: PerformanceMetrics;
}
export type StrategyResultsData = Record<string, LookbackResult>;

// ---------------------------------------------------------------------------
// /api/model  <-  model_metadata.json  (the frozen Protocol 2.0 spec)
// ---------------------------------------------------------------------------
export interface ModelMetadataData {
  protocol_version: string;
  freeze_status: string;
  primary_strategy: {
    name: string;
    lookback: number;
    decision: string;
    entry: string;
  };
  meta_model: {
    name: string;
    parameters: {
      n_estimators: number;
      max_depth: number;
      min_samples_leaf: number;
      random_state: number;
    };
    features: string;
    decision_threshold: number;
  };
  triple_barrier_method: {
    profit_target_multiplier: number;
    stop_loss_multiplier: number;
    vertical_horizon_bars: number;
    same_bar_policy: string;
  };
  position_sizing: {
    policy: string;
    reference_capital_usd: number;
    target_annualized_volatility: number;
    integer_contracts_rule: string;
    operational_execution: string;
  };
  cost_model: {
    base_usd: number;
    conservative_usd: number;
  };
}

// ---------------------------------------------------------------------------
// model_results.json  <-  NOT wired to a route in the original handoff.
// Added via app/api/model-results/route.ts (documented additive fix).
// A threshold sweep (tau_0.45 .. tau_0.75) across three candidate
// meta-models. No explicit evaluation window is recorded in the source
// file itself, so the frontend must not assert one.
// ---------------------------------------------------------------------------
export interface ThresholdResult {
  threshold: number;
  trades: number;
  filter_rate: number;
  performance: PerformanceMetrics;
}
export type ModelCandidateSweep = Record<string, ThresholdResult>;
export interface ModelResultsData {
  M1_Logistic: ModelCandidateSweep;
  M2_RandomForest: ModelCandidateSweep;
  M3_XGBoost_Macro: ModelCandidateSweep;
}

// ---------------------------------------------------------------------------
// /api/validation  <-  validation_results.json
// ---------------------------------------------------------------------------
export interface ValidationResultsData {
  system_specification: {
    primary_strategy: string;
    meta_model: string;
    feature_set: string;
    calibration_policy: string;
    decision_threshold: number;
    position_sizing: string;
    friction_policy: string;
  };
  validation_metrics: {
    candidate_trades: number;
    selected_trades: number;
    long_trades: number;
    short_trades: number;
    base_friction: PerformanceMetrics;
    conservative_friction: PerformanceMetrics;
  };
  bootstrap_uncertainty_95pct_ci: {
    win_rate: ConfidenceInterval;
    cumulative_return: ConfidenceInterval;
    sharpe_ratio: ConfidenceInterval;
  };
}

// ---------------------------------------------------------------------------
// /api/holdout  <-  holdout_results.json  (the sealed, frozen result)
// ---------------------------------------------------------------------------
export interface HoldoutResultsData {
  holdout_metadata: {
    period_start: string;
    period_end: string;
    total_trading_sessions: number;
    dataset_sha256: string;
    timestamp_evaluated: string;
  };
  comparative_systems: {
    protocol1_bollinger: { trades: number; performance: PerformanceMetrics };
    protocol2_donchian_baseline: { trades: number; performance: PerformanceMetrics };
    protocol2_random_forest_meta_model: {
      trades_candidate: number;
      trades_selected: number;
      filter_rate: number;
      base_friction: PerformanceMetrics;
      conservative_friction: PerformanceMetrics;
      stress_2ticks: PerformanceMetrics;
      stress_3ticks: PerformanceMetrics;
    };
  };
  directional_breakdown: {
    long_trades: { trades: number; performance: PerformanceMetrics };
    short_trades: { trades: number; performance: PerformanceMetrics };
  };
  regime_breakdown: {
    vix_regime: Record<string, { trades: number; performance: PerformanceMetrics }>;
    curve_regime: Record<string, { trades: number; performance: PerformanceMetrics }>;
  };
  bootstrap_uncertainty_95pct_ci: {
    win_rate: ConfidenceInterval;
    cumulative_return: ConfidenceInterval;
    sharpe_ratio: ConfidenceInterval;
  };
}

// ---------------------------------------------------------------------------
// holdout_access.json  <-  NOT wired to a route in the original handoff.
// Added via app/api/holdout-access/route.ts (documented additive fix).
// Provenance / integrity metadata for the sealed holdout — used for the
// "seal" motif (checksums, protocol version, access timestamp).
// ---------------------------------------------------------------------------
export interface HoldoutAccessData {
  holdout_start: string;
  holdout_end: string;
  access_timestamp_utc: string;
  dataset_canonical_sha256: string;
  frozen_spec_sha256: string;
  protocol_version: string;
  results_sha256: string;
}

// ---------------------------------------------------------------------------
// /api/risk  <-  risk_results.json
// ---------------------------------------------------------------------------
export interface RiskResultsData {
  reference_portfolio_capital: number;
  target_annualized_volatility: number;
  contract_point_multiplier: number;
  dimensional_formula: string;
  integer_conversion_policy: string;
  validation_continuous_contracts: {
    mean: number;
    min: number;
    max: number;
  };
  /** Histogram: contract count (as string key, e.g. "1") -> number of trades sized to it. */
  validation_integer_contracts_cap2: Record<string, number>;
  operational_conclusion: string;
}

// ---------------------------------------------------------------------------
// /api/stress-tests  <-  stress_test_results.json
// ---------------------------------------------------------------------------
export interface RegimeBucket {
  trades: number;
  performance: PerformanceMetrics;
}
export interface AnnualBucket {
  year: number;
  trades: number;
  wins: number;
  losses: number;
  performance: PerformanceMetrics;
}
export interface StressTestResultsData {
  monte_carlo_drawdowns: {
    validation_trades_count: number;
    monte_carlo_1000_reshuffles: {
      drawdown_median: number;
      drawdown_95th_percentile: number;
      drawdown_worst_case: number;
      max_consecutive_losses_median: number;
      max_consecutive_losses_95th: number;
      max_consecutive_losses_worst: number;
    };
  };
  regime_breakdowns: {
    vix_regime: Record<string, RegimeBucket>;
    curve_regime: Record<string, RegimeBucket>;
  };
  /** Keyed by calendar year, e.g. "2009". Years with zero trades are absent, not zero. */
  annual_stability: Record<string, AnnualBucket>;
  lookback_perturbations: Record<string, LookbackResult>;
  tbm_perturbations: Record<string, LookbackResult>;
}

// ---------------------------------------------------------------------------
// friction_stress.json  <-  NOT wired to a route in the original handoff.
// Added via app/api/friction-stress/route.ts (documented additive fix).
// Cost-sensitivity sweep over the Validation-period (15-trade) sample —
// NOT the holdout. Keys are scenario labels, e.g. "Base_HalfTick_16_20".
// ---------------------------------------------------------------------------
export interface FrictionScenario {
  friction_cost_usd: number;
  performance: PerformanceMetrics;
}
export type FrictionStressData = Record<string, FrictionScenario>;

// ---------------------------------------------------------------------------
// /api/features  <-  feature_metadata.json
// ---------------------------------------------------------------------------
export interface FeatureDefinition {
  name: string;
  category: string;
  formula: string;
  description: string;
}
export interface FeatureMetadataData {
  version: string;
  tier_a_features_count: number;
  features: FeatureDefinition[];
}

// ---------------------------------------------------------------------------
// /api/candidates  <-  candidates.json
// Productization-only artifact (see scripts/build_candidate_explorer_data.py):
// re-derives per-candidate detail from the frozen strategy/feature/model code
// for display. Development (2020-2022) and Final Holdout (2025-2026) only —
// each partition's aggregate figures are asserted to match the authoritative
// artifacts before this file is ever written. Validation (2023-2024) is
// deliberately excluded pending reconciliation; see
// reports/full_project_audit.md for the full diagnostic trail.
// ---------------------------------------------------------------------------
export interface CandidateRecord {
  id: string;
  partition: "development" | "final_holdout";
  signal_date: string;
  entry_date: string;
  side: "long" | "short";
  entry_price: number;
  profit_barrier: number;
  stop_barrier: number;
  /** The 13 frozen Tier-A features, as seen by the model at signal time. */
  features: Record<string, number | null>;
  predicted_probability: number;
  decision_threshold: number;
  take_trade: boolean;
  barrier_hit: "profit" | "stop" | "ambiguous_stop" | "vertical";
  /** The real, already-computed Triple-Barrier outcome: 1 = win, 0 = loss. */
  outcome_label: 0 | 1;
  return_at_touch: number;
  horizon_bars: number;
}
export interface CandidateExplorerData {
  generated_from: string;
  model_spec: string;
  note: string;
  partitions_included: string[];
  partitions_excluded: Record<string, string>;
  counts: Record<string, number>;
  candidates: CandidateRecord[];
}

// ---------------------------------------------------------------------------
// /api/trade-replay  <-  trade_replay.json
// Real OHLCV windows around each candidate in candidates.json — see
// scripts/build_trade_replay_data.py. Keyed by the same candidate `id`.
// ---------------------------------------------------------------------------
export interface ReplayBar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
}
export interface ReplayWindow {
  signal_index_in_window: number;
  bars: ReplayBar[];
}
export interface TradeReplayData {
  generated_from: string;
  note: string;
  lead_bars: number;
  windows: Record<string, ReplayWindow>;
}
