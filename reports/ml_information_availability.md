# ES-Quant-Research — ML Information Availability & Look-Ahead Protocol

## 1. Decision vs. Execution Timing Protocol

All machine learning meta-models in this research framework operate under a strict **End-of-Day Decision Point**:

```text
Information Available Up To:     Decision Point:                 Execution Fill:
Close of Day t (17:00 ET)   -->  Model Evaluated at Close[t] --> Filled at Open[t+1] (Next Morning)
```

### Absolute Anti-Leakage Rules:
1. **The Model Input Matrix $X_t$** is constructed strictly from price, volume, and derived indicators observed on or before `Close[t]`.
2. **Forbidden Inputs at Time $t$**:
   - `open[t+1]`, `high[t+1]`, `low[t+1]`, `close[t+1]`, `volume[t+1]`
   - Any multi-day indicator spanning beyond day $t$
   - Any field from `es_meta_labels_*.parquet` (`meta_label`, `event_end`, `barrier_hit`, `return_at_touch`, `exit_price`)

---

## 2. Feature-by-Feature Availability Registry

| Feature Name | Source Column | Lookback | Availability Time | Prediction Cutoff | Safe for ML Model? |
|---|---|---|---|---|---|
| `return_1d` | `close` | 1 session | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `return_5d` | `close` | 5 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `return_20d` | `close` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `dist_sma_20` | `close`, `sma_20` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `dist_sma_50` | `close`, `sma_50` | 50 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `bb_pct_b` | `close`, `bb` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `bb_bandwidth` | `close`, `bb` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `rsi_14` | `close` | 14 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `macd_hist` | `close` | 35 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `vol_realized_20d` | `log_return` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `vol_ewma_annualized` | `log_return` | ~32 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `natr_14` | `high`, `low`, `close` | 14 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `vol_ratio_20` | `volume` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** |
| `bb_signal` | `close`, `bb` | 20 sessions | Close$[t]$ (17:00 ET) | Close$[t]$ | **YES** (Primary Condition) |
| `meta_label` | Future path ($t+1 \dots t+h$) | Future | Realized at `event_end` | Future | **FORBIDDEN AS FEATURE** |
| `return_at_touch`| Future exit price | Future | Realized at `event_end` | Future | **FORBIDDEN AS FEATURE** |

---

## 3. Pre-Processing & Normalization Isolation Contract

* **Rule**: No feature scaler (e.g. `StandardScaler`, `RobustScaler`, `MinMaxScaler`), imputer, or feature selector may be fitted globally across the entire dataset.
* **Fitted Within Fold**: All scalers and transformers MUST be fitted strictly on the training partition of the active cross-validation fold:
  $$\text{scaler}.\text{fit}(X_{\text{train\_fold}}) \implies X_{\text{val\_fold}} = \text{scaler}.\text{transform}(X_{\text{val\_fold}})$$
* **Zero Global Leakage**: Any pipeline violating fold-level normalization is considered mathematically flawed and disqualified.
