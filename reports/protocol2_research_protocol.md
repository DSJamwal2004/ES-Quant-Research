# ES-Quant-Research — Master Research Protocol Version 2.0.0

## 1. Core Research Question

> **Can a trend-following primary trading hypothesis (20-Day Donchian Breakout) combined with machine learning meta-labeling establish positive risk-adjusted alpha on ES futures?**

---

## 2. Frozen Protocol 2.0 Specifications

| Dimension | Protocol 2.0 Specification | Protocol 1.0 Baseline Reference | Justification |
|---|---|---|---|
| **Primary Strategy** | **20-Day Donchian Trend Breakout** | 20-Period Bollinger Mean Reversion | Captures directional trend persistence in index futures |
| **Long Signal (+1)** | $\text{Close}_t > \max_{i=1..20}(\text{High}_{t-i})$ | $\text{Close}_t < \text{LowerBand}_{20, 2.0}$ | Trend continuation on new 20-day high |
| **Short Signal (-1)** | $\text{Close}_t < \min_{i=1..20}(\text{Low}_{t-i})$ | $\text{Close}_t > \text{UpperBB}_{20, 2.0}$ | Momentum breakdown on new 20-day low |
| **Decision Cutoff** | $\text{Close}[t]$ (17:00 ET) | $\text{Close}[t]$ (17:00 ET) | Trailing 20-day window strictly uses bars $t-20$ to $t-1$ |
| **Execution Timestamp**| $\text{Open}[t+1]$ | $\text{Open}[t+1]$ | Realistic next-day market-on-open execution |
| **TBM Profit Target** | $+2.0 \cdot \sigma_{\text{daily}}$ | $+2.0 \cdot \sigma_{\text{daily}}$ | Preserves 1:1 symmetrical barrier ratio |
| **TBM Stop Loss** | $-2.0 \cdot \sigma_{\text{daily}}$ | $-2.0 \cdot \sigma_{\text{daily}}$ | Preserves 1:1 symmetrical barrier ratio |
| **TBM Horizon ($h$)** | 10 Trading Sessions | 10 Trading Sessions | Maximum 2-week holding window |
| **Same-Bar Ambiguity** | `stop_first` (Conservative) | `stop_first` (Conservative) | Conservative zero-lookahead policy |
| **Transaction Frictions**| Base: $\$16.20$ / Cons: $\$28.70$ | Base: $\$16.20$ / Cons: $\$28.70$ | CME Globex institutional fee structure |

---

## 3. Temporal Research Partitions

1. **TRAIN (2009-05-01 → 2019-12-31)**: In-sample primary strategy evaluation and ML meta-model fitting.
2. **DEVELOPMENT (2020-01-01 → 2022-12-31)**: Primary strategy selection, threshold tuning, and feature selection.
3. **VALIDATION (2023-01-01 → 2024-12-31)**: Pre-final out-of-sample assessment (evaluated strictly once after protocol freeze).
4. **FINAL HOLDOUT (2025-01-01 → 2026-08-25)**: **STRICTLY QUARANTINED AND UNTOUCHED**.

---

## 4. Forbidden Information & Anti-Leakage Contracts
* **No Look-Ahead on Breakout Levels**: Rolling highs and lows must strictly use `shift(1)`.
* **No Future Ingestion**: No macroeconomic releases or news published after 17:00 ET may be used for day $t$'s decision.
* **No Validation-Based Parameter Tuning**: Primary strategy parameters are frozen permanently based on Train+Dev evidence alone.
