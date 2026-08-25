# ES-Quant-Research — Model Evaluation & Metrics Protocol

## Overview

Quantitative machine learning models cannot be evaluated solely on statistical fit. A meta-model must satisfy both **Machine Learning Probabilistic Quality** and **Real-World Economic Viability** after accounting for realistic market frictions.

---

## 1. Machine Learning Metrics (Statistical Layer)

Because meta-labels are naturally imbalanced (successful trades represent a minority class), naive accuracy ($\text{Accuracy} = \frac{\text{TP}+\text{TN}}{N}$) is misleading.

| Metric | Formula | Research Purpose |
|---|---|---|
| **Log-Loss (Cross-Entropy)** | $-\frac{1}{N}\sum [y \ln p + (1-y)\ln(1-p)]$ | Primary loss function; penalizes overconfident wrong predictions. |
| **Brier Score** | $\frac{1}{N}\sum (p_i - y_i)^2$ | Measures probability calibration (mean squared probability error). |
| **PR-AUC (Precision-Recall AUC)** | $\int \text{Precision}(R) \, dR$ | Key ranking metric for imbalanced positive class detection. |
| **Precision @ Threshold** | $\frac{\text{TP}}{\text{TP} + \text{FP}}$ | Proportion of filtered trades that actually succeed (minimizes false alarms). |
| **Recall @ Threshold** | $\frac{\text{TP}}{\text{TP} + \text{FN}}$ | Proportion of all viable trades captured by the meta-model. |
| **F1-Score** | $2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$ | Harmonic balance between trade quality and opportunity capture. |

---

## 2. Economic & Portfolio Metrics (Financial Layer)

All economic metrics will be evaluated in backtesting modules using side-conditioned execution:

| Metric | Formula / Definition | Target Benchmark |
|---|---|---|
| **Cumulative Return** | $\prod (1 + R_{\text{trade}}) - 1$ | Outperform baseline Bollinger strategy |
| **Annualized Return ($R_{\text{ann}}$)** | $(1 + R_{\text{cum}})^{252/N} - 1$ | Absolute return annualized |
| **Sharpe Ratio** | $\frac{R_{\text{ann}} - R_f}{\sigma_{\text{ann}}}$ | $> 1.0$ (Risk-adjusted return) |
| **Sortino Ratio** | $\frac{R_{\text{ann}} - R_f}{\sigma_{\text{downside}}}$ | $> 1.5$ (Downside-deviation adjusted return) |
| **Maximum Drawdown (MDD)** | $\max_{t} \left(\frac{\text{Peak} - \text{Trough}}{\text{Peak}}\right)$ | $< 15\%$ peak-to-trough equity decline |
| **Calmar Ratio** | $\frac{R_{\text{ann}}}{|\text{MDD}|}$ | $> 1.0$ |
| **Win Rate** | $\frac{\text{Winning Trades}}{\text{Total Trades}}$ | $> 50\%$ with positive payoff ratio |
| **Profit Factor** | $\frac{\sum \text{Gross Profits}}{\sum \text{Gross Losses}}$ | $> 1.5$ |
| **Trade Turnover** | Annual completed trade count | Stable, non-churning |
| **Transaction Cost Drag** | Total commissions + slippage | $< 15\%$ of gross P&L |

---

## 3. Realistic Friction & Transaction Cost Model

To prevent paper profitability illusions:
* **Contract Specification**: CME E-mini S&P 500 Futures (`ES`), $\$50$ multiplier per index point.
* **Tick Size**: $0.25$ index points ($\$12.50$ per tick per contract).
* **Commission Rate**: $\$0.50$ per contract per side ($\$1.00$ round-turn).
* **Exchange & NFA Fees**: $\$1.35$ per contract per side ($\$2.70$ round-turn).
* **Conservative Slippage Assumption**: $0.25$ tick ($1$ tick = $\$12.50$) per entry and exit.
* **Total Friction per Round-Turn**: $\approx \$16.20$ per contract ($\approx 0.32$ index points).
