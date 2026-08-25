# ES-Quant-Research — Stage 3D: Economic Metric Sanity & Degeneracy Audit

## Executive Summary

Stage 3C observed an extreme Sharpe ratio of **-16.017** on the Validation partition under experiment **E6** ($N=5$ trades, 0% win rate, cumulative return $-2.19\%$, max drawdown $1.81\%$).

This audit investigates the mathematical formulation, annualization mechanics, and small-sample boundary behavior of the backtesting engine metrics.

---

## 1. Mathematical Breakdown of the E6 Validation Result

In the backtesting engine (`src/backtesting/engine.py`):
1. **Trade Net Returns ($N=5$)**:
   $$\text{Returns} = [-0.393\%, -0.454\%, -0.408\%, -0.452\%, -0.504\%]$$
   - Mean Net Return per Trade: $\bar{r} = -0.4422\%$ ($-44.22$ bps).
   - Sample Standard Deviation of Trades: $\sigma_{\text{trade}} = 0.000435$ (**$4.35$ bps**).
2. **Annualization Mechanics** ($T = 2.0$ years / 504 trading sessions):
   - Annualized Return: $\mu_{\text{ann}} = (1 + \text{CumRet})^{1/T} - 1 = -1.1018\%$.
   - Annualized Volatility: $\sigma_{\text{ann}} = \sigma_{\text{trade}} \times \sqrt{\frac{N}{T}} = 0.000435 \times \sqrt{2.5} = 0.000688$ (**$6.88$ bps**).
3. **Sharpe Ratio Calculation**:
   $$\text{Sharpe} = \frac{\mu_{\text{ann}}}{\sigma_{\text{ann}}} = \frac{-0.011018}{0.000688} = \mathbf{-16.0175}$$

---

## 2. Diagnosis & Findings

* **Mathematical Correctness**: The calculation is **100% mathematically correct** according to the standard event-based Sharpe definition.
* **Statistical Degeneracy**: The value is a **small-sample statistical artifact**.
  - Because all 5 trades hit the predefined Triple-Barrier stop-loss of $\approx -0.4\%$, their return dispersion was virtually non-existent ($\sigma = 4.35$ bps).
  - Dividing a moderate negative mean by an ultra-tiny standard deviation creates an artificially massive negative Sharpe ratio.
* **Asymptotic Violation**: Event-level Sharpe ratios assume a large sample size ($N \ge 30$) with normally distributed returns. When $N < 10$, trade-level variance estimates are highly unstable.

---

## 3. Protocol Remediation & Metric Guardrails

1. **Small-Sample Guardrail**:
   - When $N_{\text{trades}} < 10$, Sharpe and Sortino ratios must be treated as **statistically uninterpretable**.
2. **Primary Evaluation Metrics on Small Samples**:
   - For low-frequency event strategies, rely strictly on:
     1. **Cumulative Net Return**
     2. **Realized Win Rate**
     3. **Profit Factor**
     4. **Maximum Drawdown**
3. **Data Integrity**: Underlying returns and trade outcomes must **never be artificially smoothed or modified** to manipulate ratio metrics.
