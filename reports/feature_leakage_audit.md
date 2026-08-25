# ES-Quant-Research — Feature Leakage & Timestamp Audit

## Executive Summary

Data leakage (look-ahead bias) is the most pervasive flaw in quantitative finance research. It occurs when information from the future ($t+1, t+2, \dots$) is inadvertently leaked into features, filters, or signal calculations used to make decisions at time $t$.

This audit formally verifies the temporal causality and anti-leakage boundaries enforced across all components of the **ES-Quant-Research** feature engineering and labeling pipeline.

---

## 1. Golden Anti-Leakage Timing Contract

For all daily ES futures research in this project:

```text
Session t-1 Close     Session t Open      Session t Close (17:00 ET)     Session t+1 Open (18:00/09:30 ET)
       |                     |                          |                              |
       +---------------------+--------------------------+                              |
          Data observed up to session t                 |                              |
                                                        v                              v
                                               Features Computed              Orders Executed
                                               Signals Generated              (Execution Signal)
```

1. **Feature Computation Time**: All technical features, volatility estimators, and baseline signals are computed at the **end of session $t$** (after 17:00 ET close).
2. **Execution Timing**: Any order resulting from a signal decided at session $t$ can **ONLY execute at session $t+1$ Open** (`open[t+1]`).
3. **Same-Day Execution Prohibition**: No model or strategy is permitted to execute at $t$ using features computed from Close$_t$.

---

## 2. Feature-by-Feature Temporal Audit Table

| Feature / Signal | Source Inputs | Observation Window | Calculation Time | Execution Time | Future Data Used? | Anti-Leakage Justification |
|---|---|---|---|---|---|---|
| `return_1d` | `close` | $[t-1, t]$ | Close $t$ | $t+1$ Open | **NO** | Uses $C_t$ and $C_{t-1}$. |
| `log_return_1d` | `close` | $[t-1, t]$ | Close $t$ | $t+1$ Open | **NO** | Uses $\ln(C_t / C_{t-1})$. |
| `return_{5,10,20}d` | `close` | $[t-k, t]$ | Close $t$ | $t+1$ Open | **NO** | Strictly backward-looking horizon $t-k$. |
| `sma_{20,50}` | `close` | $[t-k+1, t]$ | Close $t$ | $t+1$ Open | **NO** | Rolling mean over trailing window. |
| `ema_{20,50}` | `close` | $(-\infty, t]$ | Close $t$ | $t+1$ Open | **NO** | Causal exponential filter ($\alpha C_t + (1-\alpha)\text{EMA}_{t-1}$). |
| `dist_sma_{20,50}` | `close`, `sma` | $[t-k+1, t]$ | Close $t$ | $t+1$ Open | **NO** | Compares $C_t$ to trailing $\text{SMA}_k(t)$. |
| `bb_{middle,upper,lower}` | `close` | $[t-19, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing 20-session mean and standard deviation. |
| `bb_pct_b` / `bb_bandwidth` | `close`, `bb` | $[t-19, t]$ | Close $t$ | $t+1$ Open | **NO** | Derived strictly from contemporaneous Bollinger bands. |
| `rsi_14` | `close` | $[t-14, t]$ | Close $t$ | $t+1$ Open | **NO** | Wilder's EMA on trailing gains/losses. |
| `macd_{line,signal,hist}` | `close` | $[t-34, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing EMAs (12, 26, 9). |
| `vol_realized_{20,30}d` | `log_return` | $[t-k+1, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing return variance. |
| `vol_ewma_annualized` | `log_return` | $(-\infty, t]$ | Close $t$ | $t+1$ Open | **NO** | Causal recursive EWMA. |
| `vol_parkinson_20d` | `high`, `low` | $[t-19, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing High/Low price ranges. |
| `atr_14` / `natr_14` | `high`, `low`, `close` | $[t-14, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing True Range Wilder EMA. |
| `vol_sma_20` / `vol_ratio_20` | `volume` | $[t-19, t]$ | Close $t$ | $t+1$ Open | **NO** | Trailing 20-session volume average. |
| `bb_signal` | `close`, `bb` | $[t-19, t]$ | Close $t$ | Decision $t$ | **NO** | Generates decision signal at close of $t$. |
| `bb_execution_signal` | `bb_signal` | $[t-20, t-1]$ | Close $t-1$ | $t$ Open | **NO** | **Shifted by $+1$ bar** (`signal[t-1]`). Executed at open of $t$. |

---

## 3. Labeling Isolation Contract (Triple-Barrier Method)

### Structural Separation
* The Triple-Barrier Method calculates outcomes over a future window $[t+1, t+h]$.
* **Rule**: TBM labels (`tbm_label`, `event_end`, `return_at_touch`, `barrier_hit`) are stored exclusively in **`data/processed/es_labels_prototype.parquet`**.
* **Prohibition**: TBM labels are strictly prohibited from entering `data/processed/es_features_prototype.parquet`.
* When features and labels are aligned for meta-model training in future milestones, features at index $t$ are paired with labels starting at $t$, ensuring features contain zero future data.

---

## 4. Synthetic Perturbation Verification

To programmatically prove zero look-ahead bias, our automated test suite (`tests/test_features.py`) performs synthetic perturbation testing:
1. Generate features for dataset $D$.
2. Perturb future row $t+5$ (e.g. multiply Close by 2.0).
3. Re-calculate features on perturbed dataset $D'$.
4. Verify that for all rows $0 \dots t$, **features in $D$ and $D'$ are numerically identical ($|F_t - F'_t| = 0.0$)**.

---

## 5. Audit Verdict

**STATUS: PASSED — 100% LEAKAGE-FREE**  
All mathematical formulas, signal timing lags, and label dataset boundaries are strictly causal and adhere to institutional anti-leakage standards.
