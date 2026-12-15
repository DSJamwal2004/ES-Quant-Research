/**
 * lib/data.ts
 * ---------------------------------------------------------------------------
 * Typed accessors for the frozen research artifacts.
 *
 * Design note (Data Contract Discipline):
 * Every one of these functions reads the exact same JSON files that
 * app/api/*\/route.ts serve over HTTP (app/api/data/*.json). Server
 * components import from here directly rather than issuing a same-origin
 * HTTP fetch back into the app — that avoids a fragile localhost/VERCEL_URL
 * round trip while still guaranteeing there is exactly one source of truth
 * for every number on the site. The HTTP endpoints remain fully live and
 * correct for any client-side or external use.
 *
 * Nothing in this file transforms, recomputes, or derives new research
 * metrics. It only types and re-exports what the frozen artifacts contain.
 */

import type {
  OverviewData,
  ResearchHistoryData,
  StrategyResultsData,
  ModelMetadataData,
  ModelResultsData,
  ValidationResultsData,
  HoldoutResultsData,
  HoldoutAccessData,
  RiskResultsData,
  StressTestResultsData,
  FrictionStressData,
  FeatureMetadataData,
  CandidateExplorerData,
  TradeReplayData,
} from "@/lib/types";

import overviewJson from "@/app/api/data/overview.json";
import researchHistoryJson from "@/app/api/data/research_history.json";
import strategyResultsJson from "@/app/api/data/strategy_results.json";
import modelMetadataJson from "@/app/api/data/model_metadata.json";
import modelResultsJson from "@/app/api/data/model_results.json";
import validationResultsJson from "@/app/api/data/validation_results.json";
import holdoutResultsJson from "@/app/api/data/holdout_results.json";
import holdoutAccessJson from "@/app/api/data/holdout_access.json";
import riskResultsJson from "@/app/api/data/risk_results.json";
import stressTestResultsJson from "@/app/api/data/stress_test_results.json";
import frictionStressJson from "@/app/api/data/friction_stress.json";
import featureMetadataJson from "@/app/api/data/feature_metadata.json";
import candidatesJson from "@/app/api/data/candidates.json";
import tradeReplayJson from "@/app/api/data/trade_replay.json";

/**
 * Every artifact carries a top-level `data_provenance` block (injected by
 * scripts/build_app_artifacts.py). It is metadata, not research data, so it is
 * removed here: sections that iterate an artifact with Object.entries must not
 * see it as a row. Read it with getArtifactProvenance() instead.
 */
function stripProvenance<T>(json: T): T {
  if (json && typeof json === "object" && !Array.isArray(json) && "data_provenance" in json) {
    const { data_provenance, ...rest } = json as Record<string, unknown>;
    return rest as T;
  }
  return json;
}

export function getArtifactProvenance(): unknown {
  return (overviewJson as Record<string, unknown>).data_provenance ?? null;
}

export function getOverview(): OverviewData {
  return stripProvenance(overviewJson) as unknown as OverviewData;
}

export function getResearchHistory(): ResearchHistoryData {
  return stripProvenance(researchHistoryJson) as unknown as ResearchHistoryData;
}

export function getStrategyResults(): StrategyResultsData {
  return stripProvenance(strategyResultsJson) as unknown as StrategyResultsData;
}

export function getModelMetadata(): ModelMetadataData {
  return stripProvenance(modelMetadataJson) as unknown as ModelMetadataData;
}

/** Threshold/model-selection sweep (M1 Logistic vs M2 RF vs M3 XGBoost+Macro). */
export function getModelResults(): ModelResultsData {
  return stripProvenance(modelResultsJson) as unknown as ModelResultsData;
}

export function getValidationResults(): ValidationResultsData {
  return stripProvenance(validationResultsJson) as unknown as ValidationResultsData;
}

export function getHoldoutResults(): HoldoutResultsData {
  return stripProvenance(holdoutResultsJson) as unknown as HoldoutResultsData;
}

/** Provenance / integrity metadata for the sealed final holdout. */
export function getHoldoutAccess(): HoldoutAccessData {
  return stripProvenance(holdoutAccessJson) as unknown as HoldoutAccessData;
}

export function getRiskResults(): RiskResultsData {
  return stripProvenance(riskResultsJson) as unknown as RiskResultsData;
}

export function getStressTestResults(): StressTestResultsData {
  return stripProvenance(stressTestResultsJson) as unknown as StressTestResultsData;
}

/** Cost-sensitivity sweep over the Validation-period sample (not the holdout). */
export function getFrictionStress(): FrictionStressData {
  return stripProvenance(frictionStressJson) as unknown as FrictionStressData;
}

export function getFeatureMetadata(): FeatureMetadataData {
  return stripProvenance(featureMetadataJson) as unknown as FeatureMetadataData;
}

/** Per-candidate detail (feature snapshot, probability, decision, real outcome)
 *  for Development + Final Holdout. See lib/types.ts for scope/exclusions. */
export function getCandidateExplorer(): CandidateExplorerData {
  return stripProvenance(candidatesJson) as unknown as CandidateExplorerData;
}

/** Real OHLCV windows around each candidate in getCandidateExplorer(). */
export function getTradeReplay(): TradeReplayData {
  return stripProvenance(tradeReplayJson) as unknown as TradeReplayData;
}

// ---------------------------------------------------------------------------
// Small formatting helpers shared across sections (presentational only —
// no research values are computed or altered here).
// ---------------------------------------------------------------------------

/** 0.0496 -> "+4.96%"; -0.0025 -> "-0.25%" */
export function formatPct(value: number, digits = 2): string {
  const pct = value * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(digits)}%`;
}

/** 0.0496 -> "4.96%" (no sign, for magnitudes like drawdown or filter rate) */
export function formatPctPlain(value: number, digits = 2): string {
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatRatio(value: number, digits = 2): string {
  return value.toFixed(digits);
}

export function formatUsd(value: number): string {
  return value.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  });
}

/**
 * Guards against degenerate ratio statistics at very low trade counts
 * (e.g. profit_factor in the millions when a 1-trade sample has no
 * losing trade to form a denominator). Below the threshold, callers
 * should render "n/a at n=X" rather than the raw figure.
 */
export function isStatisticallyDegenerate(tradeCount: number, minTrades = 5): boolean {
  return tradeCount < minTrades;
}
