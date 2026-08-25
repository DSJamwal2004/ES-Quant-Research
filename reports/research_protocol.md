# ES-Quant-Research — Master Research Protocol (Version 1.0.0)

**Protocol Version**: `1.0.0`  
**Status**: **FROZEN**  
**Effective Date**: 2026-08-25  

---

## 1. Research Question
*Does a non-linear gradient-boosted tree meta-model (XGBoost) conditioned on multi-horizon technical indicators, market volatility regimes, and macroeconomic context improve the out-of-sample risk-adjusted returns and drawdown profile of a fixed mean-reversion trading strategy on E-mini S&P 500 futures after realistic transaction costs?*

---

## 2. Formal Hypotheses
* **Null Hypothesis ($H_0$)**: The XGBoost meta-model does not improve the out-of-sample risk-adjusted performance (Sharpe ratio and Maximum Drawdown) of the fixed Bollinger Band primary strategy on ES futures after realistic execution costs.
* **Alternative Hypothesis ($H_1$)**: The XGBoost meta-model statistically significantly improves the out-of-sample risk-adjusted performance of the fixed Bollinger Band primary strategy after realistic execution costs.
* **Secondary Hypothesis**: Incorporating point-in-time macroeconomic indicators and financial news sentiment embeddings improves meta-label classification accuracy beyond technical features alone.

---

## 3. Asset & Contract Specifications
* **Instrument**: CME E-mini S&P 500 Futures (`ES`)
* **Contract Multiplier**: $\$50$ per index point
* **Tick Size**: $0.25$ index points ($\$12.50$ per tick)
* **Exchange**: CME Globex (23-hour trading day, 18:00 ET prior day to 17:00 ET trade date)

---

## 4. Historical Data Source
* **Primary Feed**: QuantConnect Cloud Research (AlgoSeek CME US Futures Feed)
* **Historical Date Range**: `2009-05-01` to `2026-08-25` (4,375 trading sessions)
* **Continuous Splicing**: Open Interest crossover mapping (`OPEN_INTEREST`), Backwards Ratio adjustment (`BACKWARDS_RATIO`)

---

## 5. Primary Strategy Specification
* **Strategy**: Bollinger Band Mean Reversion
* **Parameters**: Lookback `period = 20`, Standard Deviation Multiplier `num_std = 2.0`
* **Signal Rules**:
  - LONG ($+1$): $\text{Close}[t] < \text{bb\_lower}[t]$
  - SHORT ($-1$): $\text{Close}[t] > \text{bb\_upper}[t]$
  - FLAT ($0$): otherwise
* **Execution Contract**: Signal decided at $\text{Close}[t]$ (17:00 ET); executed at $\text{Open}[t+1]$

---

## 6. Triple-Barrier Method & Meta-Labeling Parameters
* **Volatility Window**: 20 trading sessions (rolling sample standard deviation of daily log returns)
* **Profit Multiplier**: $2.0 \times \sigma_{\text{daily}}$ (Target in trade direction)
* **Stop Multiplier**: $2.0 \times \sigma_{\text{daily}}$ (Stop loss against trade direction)
* **Vertical Horizon**: 10 trading sessions from entry
* **Meta-Label Mapping**:
  $$\text{meta\_label} = \begin{cases} 1 & \text{if Profit Barrier hit first (Trade Succeeded)} \\ 0 & \text{if Stop Barrier hit first OR Vertical Horizon expires (Trade Failed)} \end{cases}$$
* **Vertical Expiration Policy**: `failure` ($\text{meta\_label} = 0$, adhering to standard De Prado meta-labeling formulation)
* **Same-Bar Ambiguity Policy**: `stop_first` ($\text{meta\_label} = 0$, conservative adverse execution assumption)

---

## 7. Feature Set & Tier Hierarchy
* **Tier A — Core Features (13 Features)**: `return_1d`, `return_5d`, `return_20d`, `dist_sma_20`, `dist_sma_50`, `bb_pct_b`, `bb_bandwidth`, `rsi_14`, `macd_hist`, `vol_realized_20d`, `vol_ewma_annualized`, `natr_14`, `vol_ratio_20`.
* **Tier B — Candidate Features (14 Features)**: `log_return_1d`, `return_10d`, `sma_20`, `sma_50`, `ema_20`, `ema_50`, `macd_line`, `macd_signal`, `vol_realized_30d`, `vol_annualized_20d`, `vol_annualized_30d`, `vol_parkinson_20d`, `vol_parkinson_30d`, `atr_14`, `vol_sma_20`.
* **Tier C — Experimental Features**: Macroeconomic time series, FinBERT sentiment embeddings, HMM regime labels.

---

## 8. Temporal Research Split
1. **TRAIN**: `2009-05-01` to `2019-12-31` (2,698 sessions, 297 trade candidates)
2. **DEVELOPMENT**: `2020-01-01` to `2022-12-31` (758 sessions, 124 trade candidates) — Model selection & tuning
3. **VALIDATION**: `2023-01-01` to `2024-12-31` (504 sessions, 60 trade candidates) — Pre-final assessment
4. **FINAL HOLDOUT**: `2025-01-01` to `2026-08-25` (415 sessions, 40 trade candidates) — Untouched locked evaluation

---

## 9. Validation Methodology
* **Cross-Validation Scheme**: Purged Group Time-Series Split (5 temporal folds)
* **Purging**: Training observations overlapping in future event horizon with validation folds are purged
* **Embargo**: $1\%$ temporal buffer applied following test blocks
* **Normalization**: Scalers fitted exclusively within train fold of active split

---

## 10. Model Evaluation Order
* **Model 0**: Naive Baseline (Always accept primary signal / majority class prior)
* **Model 1**: Regularized Logistic Regression (Linear baseline)
* **Model 2**: Random Forest (Nonlinear bagging ensemble)
* **Model 3**: XGBoost (Gradient boosted decision trees)
* *(Deep learning models are strictly excluded in Stage 3)*

---

## 11. Experiment Sequence (E0 to E6)
* **E0**: Primary Bollinger Strategy Baseline Alone
* **E1**: Logistic Regression Meta-Model + Tier A Features
* **E2**: Random Forest Meta-Model + Tier A Features
* **E3**: XGBoost Meta-Model + Tier A Features
* **E4**: XGBoost + Tier A + Macroeconomic Features
* **E5**: XGBoost + Tier A + Financial Sentiment Features
* **E6**: Multimodal XGBoost (Tier A + Macro + Sentiment)

---

## 12. Metrics Protocol
* **ML Layer**: Log-Loss, Brier Score, PR-AUC, Precision, Recall, F1-Score
* **Economic Layer**: Cumulative Return, Annualized Return, Sharpe Ratio, Sortino Ratio, Maximum Drawdown, Calmar Ratio, Win Rate, Profit Factor, Turnover, Friction Sensitivity

---

## 13. Friction & Execution Assumptions
* **Round-Turn Cost**: $\$1.00$ commission + $\$2.70$ fees + $0.50$ tick slippage ($\$25.00$) = $\approx \$28.70$ per contract ($\approx 0.57$ index points).

---

## 14. Final Holdout Rule
* **Rule of Single Inspection**: The final holdout partition (`2025-01-01` to `2026-08-25`) is read **EXACTLY ONCE** for final research publication results.
* If any hyperparameter, feature, or threshold is modified following holdout inspection, the holdout is considered contaminated and invalidated.

---

## 15. Forbidden Practices
1. Fitting scalers/transformers on the full dataset before cross-validation.
2. Including any field from `es_meta_labels_*.parquet` in the feature matrix $X_t$.
3. Executing trades at $t$ using Close$[t]$ prices.
4. Using random shuffle cross-validation on time-series data.
5. Cherry-picking favorable temporal windows.
6. Altering this protocol document without incrementing the protocol version.
