# ES-Quant-Research — E0 Primary Baseline Strategy Results

## Overview

Experiment **E0** establishes the benchmark performance of the **Primary Bollinger Band Mean Reversion Strategy** operating without any machine learning meta-model filter.

Under this baseline, every candidate trade signal ($S_t \in \{-1, +1\}$) generated at $\text{Close}[t]$ is unconditionally executed at $\text{Open}[t+1]$ and evaluated until exit by the frozen Triple-Barrier parameters ($\text{PT} = 2.0\sigma, \text{SL} = 2.0\sigma, h = 10$).

---

## 1. Performance Across Pre-Final Partitions

All results are evaluated with realistic futures execution friction:
* **Base Friction**: $\$16.20$ per round-turn ($\$0.324$ index points).
* **Conservative Friction**: $\$28.70$ per round-turn ($\$0.574$ index points).

> [!IMPORTANT]
> **Final Holdout Isolation**: In strict accordance with Protocol Version 1.0.0, the final holdout period (`2025-01-01` to `2026-08-25`) is quarantined and NOT included in this baseline report.

---

### Summary Table (Base Friction: $16.20 / trade)

| Partition | Date Range | Sessions | Total Trades | Win Rate | Profit Factor | Cumulative Return | Annualized Return | Sharpe Ratio | Max Drawdown |
|---|---|---|---|---|---|---|---|---|---|
| **TRAIN** | 2009-05-01 to 2019-12-31 | 2,698 | 297 | 2.69% | 0.0886 | **-67.91%** | -10.13% | **-10.154** | **67.67%** |
| **DEVELOPMENT** | 2020-01-01 to 2022-12-31 | 758 | 124 | 3.23% | 0.1257 | **-40.90%** | -15.93% | **-7.205** | **40.71%** |
| **VALIDATION** | 2023-01-01 to 2024-12-31 | 504 | 60 | 6.67% | 0.2218 | **-18.30%** | -9.61% | **-2.933** | **17.99%** |
| **TOTAL PRE-FINAL** | 2009-05-01 to 2024-12-31 | 3,960 | 481 | 3.33% | 0.1145 | **-84.45%** | -11.08% | **-11.231** | **84.34%** |

---

### Summary Table (Conservative Friction: $28.70 / trade)

| Partition | Date Range | Sessions | Total Trades | Win Rate | Profit Factor | Cumulative Return | Annualized Return | Sharpe Ratio | Max Drawdown |
|---|---|---|---|---|---|---|---|---|---|
| **TRAIN** | 2009-05-01 to 2019-12-31 | 2,698 | 297 | 2.69% | 0.0877 | **-68.04%** | -10.17% | **-10.198** | **67.80%** |
| **DEVELOPMENT** | 2020-01-01 to 2022-12-31 | 758 | 124 | 3.23% | 0.1245 | **-41.01%** | -15.98% | **-7.243** | **40.81%** |
| **VALIDATION** | 2023-01-01 to 2024-12-31 | 504 | 60 | 6.67% | 0.2204 | **-18.40%** | -9.66% | **-2.950** | **18.09%** |
| **TOTAL PRE-FINAL** | 2009-05-01 to 2024-12-31 | 3,960 | 481 | 3.33% | 0.1134 | **-84.61%** | -11.13% | **-11.282** | **84.49%** |

---

## 2. Key Findings & Quantitative Rationale

1. **Severe Degradation of Unfiltered Mean-Reversion**: Taking every standard Bollinger Band breakout/penetration without secondary regime filtering leads to persistent capital decay (Sharpe ratios ranging from $-2.93$ to $-10.15$). Strong trend runs and momentum continuations blow through the counter-trend entry points, triggering stop losses before mean-reversion occurs.
2. **The Role of the Meta-Model**: The primary strategy functions as a high-recall candidate generator ($N=481$ trade ideas). The ML meta-model's objective is to act as a **precision filter**, identifying and executing only the subset of candidate trades with a high probability of success while suppressing the toxic losing trades.
