/** Browser client for the Research API, via the same-origin /engine proxy. */
import type {
  CompareEntry, DatasetDetail, DatasetSummary, Experiment, ExperimentConfig, ExperimentSummary,
} from "@/lib/lab/types";

const BASE = "/engine";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function detailToMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const e = d as { loc?: (string | number)[]; msg?: string };
        const where = (e.loc ?? []).filter((x) => x !== "body").join(".");
        return where ? `${where}: ${e.msg}` : e.msg;
      })
      .join("; ");
  }
  return "Request failed.";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { ...init, cache: "no-store" });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      msg = detailToMessage(body.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, msg);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<{ status: string; engine: string; datasets: number; auth_required_for_writes: boolean }>("/health"),
  datasets: () => request<DatasetSummary[]>("/datasets"),
  dataset: (id: string) => request<DatasetDetail>(`/datasets/${encodeURIComponent(id)}`),
  experiments: (limit = 100) => request<ExperimentSummary[]>(`/experiments?limit=${limit}`),
  experiment: (id: string) => request<Experiment>(`/experiments/${encodeURIComponent(id)}`),
  run: (body: { dataset_id: string; name: string; notes?: string; config: ExperimentConfig }) =>
    request<Experiment>("/experiments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  rerun: (id: string) => request<Experiment>(`/experiments/${encodeURIComponent(id)}/rerun`, { method: "POST" }),
  remove: (id: string) => request<{ deleted: string }>(`/experiments/${encodeURIComponent(id)}`, { method: "DELETE" }),
  compare: (ids: string[]) =>
    request<{ experiments: CompareEntry[] }>(`/compare?ids=${ids.map(encodeURIComponent).join(",")}`),
  tradesCsvUrl: (id: string) => `${BASE}/experiments/${encodeURIComponent(id)}/trades.csv`,
  equityCsvUrl: (id: string) => `${BASE}/experiments/${encodeURIComponent(id)}/equity.csv`,
};

export const DEFAULT_CONFIG: ExperimentConfig = {
  strategy: {
    lookback: 20, allow_long: true, allow_short: true, profit_multiplier: 2.0, stop_multiplier: 2.0,
    horizon: 10, vol_window: 20, min_daily_vol: 0.001,
  },
  sizing: { mode: "vol_target", target_annual_vol: 0.125, fixed_contracts: 1, min_contracts: 1, max_contracts: 2, base: "equity" },
  costs: { point_value: 50, tick_size: 0.25, commission_per_side: 0.5, fees_per_side: 1.35, slippage_ticks_per_side: 0.25 },
  meta_filter: {
    enabled: false, threshold: 0.5, retrain_every: 252, min_train_events: 40, warmup_policy: "take",
    include_side_feature: false, n_estimators: 100, max_depth: 3, min_samples_leaf: 5, random_state: 42,
  },
  initial_capital: 100_000,
  risk_free_annual: 0,
  start: null,
  end: null,
};
