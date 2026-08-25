# ES-Quant-Research — Stage 4A: Protocol 2.0 Primary Strategy Research Results

## Executive Summary

Stage 4A conducted a rigorous empirical evaluation of 5 primary trading strategy hypotheses across 16 historical years (2009–2024, 3,960 sessions) to identify the optimal primary hypothesis for **Protocol 2.0**.

> [!IMPORTANT]
> **No Machine Learning in Stage 4A**: Evaluated purely as deterministic primary strategies under the frozen Triple-Barrier Method (PT $2.0\sigma$, SL $2.0\sigma$, $h=10$) with full CME Globex transaction frictions.
> **Final Holdout (`2025-01-01` to `2026-08-25`)**: Strictly quarantined and 100% untouched.

---

## 1. Protocol 1.0 Reference Baseline

Documented in [reports/protocol2_baseline_reference.md](file:///c:/Projects/ES-Quant-Research/reports/protocol2_baseline_reference.md):
* **S0 Bollinger Mean Reversion Baseline**:
  - Total Trades: 481 (133 Longs, 348 Shorts)
  - Win Rate: **24.32%** | Profit Factor: **0.301**
  - Cumulative Net Return: **-88.70%** | Annualized: **-12.95%** | Max Drawdown: **88.63%** | Sharpe: **-2.938**
* **Root Cause of Protocol 1.0 Failure**: S&P 500 futures on daily bars exhibit persistent trend momentum rather than immediate mean reversion. Counter-trend shorting into new highs produced severe, repeated stop-outs.

---

## 2. Protocol 2.0 Candidate Strategy Specifications

1. **S1 — Donchian Trend Breakout (20-day)**:
   - Long: $\text{Close}_t > \max_{i=1..20}(\text{High}_{t-i})$
   - Short: $\text{Close}_t < \min_{i=1..20}(\text{Low}_{t-i})$
2. **S1b — Donchian Trend Breakout (50-day)**:
   - Long: $\text{Close}_t > \max_{i=1..50}(\text{High}_{t-i})$
   - Short: $\text{Close}_t < \min_{i=1..50}(\text{Low}_{t-i})$
3. **S2 — Trend-Aligned Mean Reversion**:
   - Long: $\text{Close}_t < \text{LowerBB}_{20, 2.0}$ AND $\text{Close}_t > \text{SMA}_{200}$
   - Short: $\text{Close}_t > \text{UpperBB}_{20, 2.0}$ AND $\text{Close}_t < \text{SMA}_{200}$
4. **S3 — Volatility Breakout**:
   - Long: S1 Breakout AND $\text{VolRatio}_{5/20} > 1.0$ (Realized volatility expansion)
   - Short: S1 Breakdown AND $\text{VolRatio}_{5/20} > 1.0$
5. **S4 — Hybrid Trend Pullback**:
   - Long: $\text{Close}_t > \text{SMA}_{50}$ AND $\text{RSI}_{14} < 40$
   - Short: $\text{Close}_t < \text{SMA}_{50}$ AND $\text{RSI}_{14} > 60$

---

## 3. Economic Backtest Performance (2009–2024, 3,960 Sessions)

| Strategy Candidate | Trades ($N$) | Longs | Shorts | Win Rate | Profit Factor | Cumulative Net Return | Annualized Return | Sharpe Ratio | Max Drawdown |
|---|---|---|---|---|---|---|---|---|---|
| **S0: Bollinger Baseline** | 481 | 133 | 348 | 24.32% | 0.301 | **-88.70%** | -12.95% | -2.938 | 88.63% |
| **S1: Donchian Breakout (20d)** | **209** | **149** | **60** | **55.98%** | **1.865** | **+93.40%** | **+4.29%** | **+0.920** | **11.90%** |
| **S1b: Donchian Breakout (50d)** | 180 | 130 | 50 | 56.67% | 1.954 | **+84.13%** | +3.96% | +0.899 | 10.98% |
| **S2: Trend-Aligned MR** | 108 | 61 | 47 | 25.00% | 0.284 | **-39.54%** | -3.15% | -1.515 | 39.91% |
| **S3: Volatility Breakout** | 96 | 67 | 29 | 55.21% | 1.740 | **+30.13%** | +1.69% | +0.562 | 8.10% |
| **S4: Hybrid Trend Pullback** | 3 | 1 | 2 | 66.67% | 2.319 | +0.91% | +0.06% | 0.153 | 0.69% |

* Under Conservative Friction ($\$28.70$/trade), S1 achieves **+91.32% cumulative return** (Sharpe **+0.904**, Max Drawdown **12.00%**, Profit Factor **1.846**).

---

## 4. S1 Trend-Following Breakout: Detailed Regime Breakdown

| Market Regime | Trade Count ($N$) | Longs | Shorts | Win Rate | Cumulative Net Return | Sharpe Ratio | Max Drawdown | Profit Factor |
|---|---|---|---|---|---|---|---|---|
| **HIGH_VOL** | 69 | 43 | 26 | **60.87%** | **+63.58%** | **+0.896** | **8.37%** | **3.135** |
| **NORMAL_VOL** | 56 | 41 | 15 | **58.93%** | **+14.66%** | **+0.477** | **4.02%** | **1.725** |
| **LOW_VOL** | 79 | 61 | 18 | 46.84% | **-3.32%** | -0.104 | 11.10% | 0.914 |
| **NORMAL_SLOPE** | 78 | 57 | 21 | **62.82%** | **+69.13%** | **+0.959** | **5.51%** | **3.221** |
| **STEEP_CURVE** | 88 | 66 | 22 | **54.55%** | **+17.23%** | **+0.457** | **8.07%** | **1.504** |
| **INVERTED_CURVE** | 43 | 26 | 17 | 46.51% | **-2.46%** | -0.088 | 12.97% | 0.897 |

---

## 5. Structural LONG vs. SHORT Asymmetry (S1 Breakout)

* **LONG Side ($N=149$)**: Win Rate: **52.35%**, CumRet: **+18.78%**, Sharpe: **+0.393**, Max Drawdown: **12.02%**, Profit Factor: **1.317**.
* **SHORT Side ($N=60$)**: Win Rate: **65.00%**, CumRet: **+62.82%**, Sharpe: **+0.885**, Max Drawdown: **5.93%**, Profit Factor: **3.262**!
* **Key Finding**: In equity futures, breakdowns to new 20-day lows experience high-velocity downward panic momentum that rapidly hits the $2.0\sigma$ profit target. Unlike counter-trend mean reversion shorts (which were disastrous in Protocol 1.0), **trend-following short breakouts are exceptionally profitable**.

---

## 6. Reasons for Rejection of Alternative Candidates

1. **Rejection of S2 (Trend-Aligned Mean Reversion)**: Filtering Bollinger by the 200-day SMA cut losses by 55%, but the strategy remained deeply negative ($-39.54\%$ cumulative loss, $25\%$ win rate), proving that mean reversion itself is structurally flawed on daily ES bars.
2. **Rejection of S4 (Hybrid Trend Pullback)**: With only 3 candidate trades in 16 years, the strategy suffers from severe signal sparsity and cannot serve as a viable research foundation.
3. **Rejection of S3 (Volatility Breakout)**: While profitable (+30.13%), the vol ratio filter reduced trade sample size by 54% without improving Sharpe (+0.562 vs +0.920 for S1).

---

## 7. Protocol 2.0 Frozen Primary Candidate: S1 (20-Day Donchian Breakout)

* **Primary Hypothesis**: 20-Day Donchian Trend Breakout (Close > 20-day High $\to$ Long, Close < 20-day Low $\to$ Short).
* **Next Steps for Stage 4B**:
  1. Build feature engineering matrix aligned with S1 breakout events.
  2. Train E4 XGBoost meta-model to filter out false breakouts during Low Volatility / Inverted Curve regimes.
  3. Evaluate the combined Protocol 2.0 meta-labeled system.

---

## 8. Quality Gates & Test Results

* **Pytest Suite**: **139 / 139 tests passed [OK]**.
  - `tests/test_strategy_candidates.py`: Verified S1 Donchian causality (shift(1) trailing max), S2 trend filter logic, and strict holdout quarantine.
* Quality checks (`scripts/check_environment.py`, `scripts/check_data.py`, `compileall`): **Passed [OK]**.
* **Git Commit**: `feat(strategy): evaluate Protocol 2.0 primary strategy candidates` (not pushed).
