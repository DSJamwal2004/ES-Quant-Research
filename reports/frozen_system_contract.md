# Protocol 2.0 — Authoritative Frozen System Contract

## System Identification & Immutability Notice
* **Protocol Name**: Protocol 2.0 Frozen System
* **Protocol Version**: `2.0.0`
* **Status**: `LOCKED_AND_IMMUTABLE`
* **Authoritative Reference**: `experiments/stage4d/final_frozen_system_spec.json`
* **Dataset Scope**: Continuous Daily E-mini S&P 500 Futures (ES) (`2009-05-01` to `2026-08-25`)

---

## 1. Primary Strategy Specification
* **Strategy Name**: 20-Day Donchian Trend Breakout
* **Lookback Window**: $L = 20$ trading sessions
* **Decision Rule (Evaluated at $\text{Close}[t]$)**:
  - **LONG (+1)**: $\text{Close}_t > \max_{i=1..20}(\text{High}_{t-i})$
  - **SHORT (-1)**: $\text{Close}_t < \min_{i=1..20}(\text{Low}_{t-i})$
  - **FLAT (0)**: Otherwise
* **Execution Timing**: $\text{Open}[t+1]$ (Market on Open at the next trading session open)
* **Execution Lag**: Exactly 1 trading bar

---

## 2. Triple-Barrier Method & Meta-Labeling
* **Profit Target**: $+2.0 \times \sigma_{\text{realized}, 20\text{d}, t}$ (side-conditioned)
* **Stop Loss**: $-2.0 \times \sigma_{\text{realized}, 20\text{d}, t}$ (side-conditioned)
* **Vertical Barrier (Horizon)**: $h = 10$ trading sessions
* **Same-Bar Ambiguity Policy**: `stop_first` (resolved conservatively to stop-loss hit first)
* **Meta-Label Semantics**:
  - $Y_i = 1$: Profit barrier touched first (Trade Succeeded)
  - $Y_i = 0$: Stop barrier touched first OR vertical horizon expired (Trade Failed / Timed Out)

---

## 3. Meta-Model Architecture
* **Algorithm**: Random Forest Classifier (`sklearn.ensemble.RandomForestClassifier`)
* **Pipeline Preprocessing**: Median SimpleImputer (`sklearn.impute.SimpleImputer(strategy='median')`)
* **Hyperparameters**:
  - `n_estimators`: 100
  - `max_depth`: 3
  - `min_samples_leaf`: 5
  - `random_state`: 42
* **Training Partition**: TRAIN Only (`2009-05-01` to `2019-12-31`)
* **Decision Policy**: Trade executed if and only if $P(\text{success} \mid X_t) \ge 0.50$ (Raw Probabilities)

---

## 4. Frozen 13 Tier-A Technical Features
All features computed strictly using information known at or before $\text{Close}[t]$:
1. `return_1d`: 1-day simple return ($\text{Close}_t / \text{Close}_{t-1} - 1$)
2. `return_5d`: 5-day price momentum ($\text{Close}_t / \text{Close}_{t-5} - 1$)
3. `return_20d`: 20-day price momentum ($\text{Close}_t / \text{Close}_{t-20} - 1$)
4. `dist_sma_20`: Normalized distance from 20-day mean ($(\text{Close}_t - \text{SMA}_{20}) / \text{SMA}_{20}$)
5. `dist_sma_50`: Normalized distance from 50-day mean ($(\text{Close}_t - \text{SMA}_{50}) / \text{SMA}_{50}$)
6. `bb_pct_b`: Normalized position within Bollinger envelope ($(\text{Close}_t - \text{Lower}) / (\text{Upper} - \text{Lower})$)
7. `bb_bandwidth`: Bollinger bandwidth squeeze ($(\text{Upper} - \text{Lower}) / \text{Middle}$)
8. `rsi_14`: 14-day Wilder smoothed Relative Strength Index
9. `macd_hist`: MACD histogram (MACD line - Signal line with 12/26/9 parameters)
10. `vol_realized_20d`: 20-day rolling standard deviation of daily log returns
11. `vol_ewma_annualized`: RiskMetrics EWMA annualized volatility ($\lambda = 0.94$)
12. `natr_14`: Normalized Average True Range ($\text{ATR}_{14} / \text{Close}_t \times 100$)
13. `vol_ratio_20`: Relative volume participation ($\text{Volume}_t / \text{SMA}_{20}(\text{Volume})$)

---

## 5. Position Sizing & Risk Management
* **Policy Name**: Integer Contract Volatility Parity
* **Target Annualized Volatility**: $\sigma_{\text{target}} = 12.5\%$ ($0.125$)
* **Reference Portfolio Capital**: $C = \$100,000$
* **ES Point Multiplier**: $M = \$50$ per index point
* **Continuous Sizing Formula**:
  $$N_{\text{cont}, t} = \frac{C \times \sigma_{\text{target}}}{P_{\text{entry}, t} \times 50 \times \sigma_{\text{realized}, 20\text{d}, t} \times \sqrt{252}}$$
* **Executable Integer Sizing Policy**:
  $$N_t = \text{clip}\left(\left\lfloor N_{\text{cont}, t} + 0.5 \right\rfloor, 1, N_{\text{max}}\right)$$
* **Maximum Position Cap**: $N_{\text{max}} = 2$ contracts (Deterministically maps to 1 ES contract on $\$100\text{k}$ equity).

---

## 6. Institutional Cost Model (CME Globex ES)
* **Base Friction**: $\$1.00$ commission + $\$2.70$ exchange/NFA fees + $0.50$ tick slippage ($\$12.50$) = **$\$16.20$ / trade** ($0.324$ ES pts)
* **Conservative Friction**: $\$1.00$ commission + $\$2.70$ exchange/NFA fees + $1.00$ tick slippage ($\$25.00$) = **$\$28.70$ / trade** ($0.574$ ES pts)
* **Stress 2-Ticks**: $\$41.20$ / trade
* **Stress 3-Ticks**: $\$53.70$ / trade

---

## 7. Frozen Partition & Evaluation Structure
* **TRAIN**: `2009-05-01` $\to$ `2019-12-31` (116 candidate breakouts, model training only)
* **DEVELOPMENT**: `2020-01-01` $\to$ `2022-12-31` (67 candidate breakouts, threshold & sizing selection only)
* **VALIDATION**: `2023-01-01` $\to$ `2024-12-31` (26 candidate breakouts, single out-of-sample test)
* **FINAL HOLDOUT (CLOSED)**: `2025-01-01` $\to$ `2026-08-25` (7 candidate breakouts, 2 trades selected, immutable Category B Inconclusive)
