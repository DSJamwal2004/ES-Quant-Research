# ES-Quant-Research — Meta-Labeling Data Contract & Protocol

## Overview

This contract establishes the formal specification for **Side-Conditioned Meta-Labeling** (Marcos López de Prado) in the **ES-Quant-Research** repository.

Meta-labeling decouples trade direction from trade sizing / filtration:
1. **Primary Strategy**: Decides the trade direction ($\text{LONG } (+1) \text{ or } \text{SHORT } (-1)$).
2. **Meta-Model (Stage 3 XGBoost)**: Decides whether to take the trade ($P(\text{Success}) > \text{threshold}$) and optionally sizes the position.

---

## 1. Meta-Labeling Architectural Flow

```text
Session t Close (17:00 ET)     Session t+1 Open (18:00/09:30 ET)     Future Horizon (t+1 to t+1+h)
            |                                  |                                     |
            v                                  v                                     v
   Features Computed                Order Executed                     Price Path Traversed
   Primary Signal Decided           P_entry = Open[t+1]                First Barrier Hit
   bb_signal in {-1, +1}            Side-Conditioned Barriers Set      meta_label in {0, 1}
```

---

## 2. Formal Specification & Interfaces

### A. Input Signal (Primary Model)
* **Variable**: `bb_signal` (or any secondary strategy signal)
* **Allowed Values**:
  - `+1`: LONG candidate trade
  - `-1`: SHORT candidate trade
  - `0`: FLAT (no candidate trade — **no meta-label event is generated**)
* **Decision Time**: Close of trading session $t$ (using information known strictly up to $t$).

### B. Trade Entry Execution
* **Execution Timestamp**: Open of trading session $t+1$ (`timestamp[t+1]`).
* **Entry Price**: $P_{\text{entry}} = \text{Open}[t+1]$.
* **Volatility Parameter**: $\sigma_t$ (20-day sample daily standard deviation known at close of $t$).

### C. Side-Conditioned Horizontal Barriers
* **For LONG Candidate Trades (`bb_signal` = $+1$)**:
  - $\text{Profit Target } (U) = P_{\text{entry}} \times (1 + \text{profit\_multiplier} \times \sigma_t)$
  - $\text{Stop Loss } (L) = P_{\text{entry}} \times (1 - \text{stop\_multiplier} \times \sigma_t)$
* **For SHORT Candidate Trades (`bb_signal` = $-1$)**:
  - $\text{Profit Target } (L) = P_{\text{entry}} \times (1 - \text{profit\_multiplier} \times \sigma_t)$
  - $\text{Stop Loss } (U) = P_{\text{entry}} \times (1 + \text{stop\_multiplier} \times \sigma_t)$
* **Vertical Barrier**: $t_{\text{max}} = \text{timestamp}[\min(t + 1 + h - 1, N-1)]$ where $h = \text{vertical\_horizon}$.

### D. Target Semantics (`meta_label`)
$$\text{meta\_label} = \begin{cases} 1 & \text{if Profit Barrier is touched first (Trade Succeeded)} \\ 0 & \text{if Stop Barrier is touched first OR Vertical Horizon expires (Trade Failed / Timed Out)} \end{cases}$$

### E. Same-Bar Double Breach Policy
* In daily OHLC data where both barriers fall within the daily range $[\text{Low}_j, \text{High}_j]$, the event is flagged as `ambiguous_stop` and resolved conservatively to **$\text{meta\_label} = 0$ (Stop-Loss First)**.

---

## 3. Strict Anti-Leakage & Governance Rules

1. **Forbidden Feature Inputs**: No meta-label field (`meta_label`, `event_end`, `barrier_hit`, `return_at_touch`, `exit_price`) may ever be included in the feature dataset (`es_features_*.parquet`).
2. **Dataset Isolation**: Meta-labels are stored exclusively in dedicated datasets (`data/processed/es_meta_labels_full.parquet` and `data/processed/es_meta_labels_prototype.parquet`).
3. **Label Availability**: The outcome $\text{meta\_label}$ becomes known ONLY after `event_end` is reached in real time.
4. **Purged / Embargoed Alignment**: In Stage 3 ML cross-validation (Purged K-Fold), train and test splits must purge training samples whose event intervals $[t_{\text{start}}, t_{\text{end}}]$ overlap with test intervals.

---

## 4. Metadata Schema Contract

Each row in `es_meta_labels_*.parquet` strictly conforms to:

| Column Name | Type | Description |
|---|---|---|
| `signal_timestamp` | `datetime64[ns, America/New_York]` | Decision timestamp at Close$[t]$ |
| `signal_side` | `int64` | Primary signal direction ($+1$ LONG, $-1$ SHORT) |
| `entry_timestamp` | `datetime64[ns, America/New_York]` | Trade execution timestamp at Open$[t+1]$ |
| `entry_price` | `float64` | Execution fill price ($\text{Open}[t+1]$) |
| `profit_barrier` | `float64` | Profit target price level |
| `stop_barrier` | `float64` | Stop loss price level |
| `vertical_barrier` | `datetime64[ns, America/New_York]` | Maximum holding horizon timestamp |
| `event_start` | `datetime64[ns, America/New_York]` | Event start timestamp ($\text{Open}[t+1]$) |
| `event_end` | `datetime64[ns, America/New_York]` | Barrier touch or exit timestamp |
| `exit_price` | `float64` | Price at exit |
| `barrier_hit` | `string` | `"profit"`, `"stop"`, `"vertical"`, `"ambiguous_stop"` |
| `meta_label` | `int64` | Binary target ($1 = \text{Success}, 0 = \text{Failure}$) |
| `return_at_touch` | `float64` | Directional percentage return of the trade |
| `horizon_bars` | `int64` | Holding period in bars ($\ge 1$) |
