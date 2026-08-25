# ES-Quant-Research — Feature Catalog & Specification

## Overview

This catalog defines the comprehensive mathematical, temporal, and operational specifications for all technical indicators, volatility estimators, return metrics, and trading signals in the **ES-Quant-Research** feature engineering pipeline.

All features are strictly parameterized via `configs/features.yaml`.

---

## 1. Return Features

### `return_1d`
* **Formula**: $R_t = \frac{C_t}{C_{t-1}} - 1$
* **Inputs**: `close`
* **Lookback**: 1 session (requires $t-1$)
* **Availability**: End of session $t$ (17:00 ET)
* **Interpretation**: 1-day percentage price change.
* **Limitations**: Non-additive across time horizons.
* **Leakage Risk**: Zero when indexed by session $t$.

### `log_return_1d`
* **Formula**: $r_t = \ln\left(\frac{C_t}{C_{t-1}}\right) = \ln(C_t) - \ln(C_{t-1})$
* **Inputs**: `close`
* **Lookback**: 1 session
* **Availability**: End of session $t$ (17:00 ET)
* **Interpretation**: Continuously compounded 1-day return. Additive across time.
* **Limitations**: Requires strictly positive prices ($C > 0$).
* **Leakage Risk**: Zero.

### `return_5d`, `return_10d`, `return_20d`
* **Formula**: $R_t(k) = \frac{C_t}{C_{t-k}} - 1$
* **Inputs**: `close`
* **Lookback**: $k \in \{5, 10, 20\}$ sessions
* **Availability**: End of session $t$
* **Interpretation**: Multi-day momentum and trend velocity.
* **Limitations**: First $k$ observations in a dataset are NaN.
* **Leakage Risk**: Zero (strictly uses $C_t$ and $C_{t-k}$).

---

## 2. Trend Features

### `sma_20` / `sma_50`
* **Formula**: $\text{SMA}_k(t) = \frac{1}{k} \sum_{i=0}^{k-1} C_{t-i}$
* **Inputs**: `close`
* **Lookback**: 20 / 50 sessions
* **Availability**: End of session $t$
* **Interpretation**: Rolling average price over the lookback horizon. Smooths short-term noise.
* **Limitations**: Lags rapid price turning points. `sma_50` is NaN on datasets with $< 50$ rows.
* **Leakage Risk**: Zero (strictly backward-looking rolling mean).

### `ema_20` / `ema_50`
* **Formula**: $\text{EMA}_t = \alpha C_t + (1 - \alpha) \text{EMA}_{t-1}, \quad \alpha = \frac{2}{\text{span} + 1}$
* **Inputs**: `close`
* **Lookback**: 20 / 50 sessions (effective memory)
* **Availability**: End of session $t$
* **Interpretation**: Exponentially weighted trend indicator placing higher weight on recent closes.
* **Limitations**: Sensitive to initialization values during early warmup bars.
* **Leakage Risk**: Zero.

### `dist_sma_20` / `dist_sma_50`
* **Formula**: $\text{dist}_k(t) = \frac{C_t - \text{SMA}_k(t)}{\text{SMA}_k(t)}$
* **Inputs**: `close`, `sma_20` / `sma_50`
* **Lookback**: 20 / 50 sessions
* **Availability**: End of session $t$
* **Interpretation**: Normalized percentage deviation from moving average (mean-reversion / trend extension metric).
* **Limitations**: Scale varies with volatility regime.
* **Leakage Risk**: Zero.

---

## 3. Bollinger Band Features

### `bb_middle`, `bb_upper`, `bb_lower`
* **Formula**:
  - $\text{Middle}_t = \text{SMA}_{20}(t)$
  - $\text{Upper}_t = \text{Middle}_t + 2.0 \cdot \sigma_{20}(t)$
  - $\text{Lower}_t = \text{Middle}_t - 2.0 \cdot \sigma_{20}(t)$
* **Inputs**: `close`
* **Lookback**: 20 sessions
* **Availability**: End of session $t$
* **Interpretation**: Dynamic volatility envelope around 20-day mean.
* **Limitations**: Assumes quasi-normal distribution of returns over 20-day window.
* **Leakage Risk**: Zero.

### `bb_pct_b`
* **Formula**: $\%B_t = \frac{C_t - \text{Lower}_t}{\text{Upper}_t - \text{Lower}_t}$
* **Inputs**: `close`, `bb_upper`, `bb_lower`
* **Lookback**: 20 sessions
* **Availability**: End of session $t$
* **Interpretation**: Location of Close relative to bands ($> 1.0$ = above upper band, $< 0.0$ = below lower band, $0.5$ = at middle band).
* **Limitations**: Can exceed $[0, 1]$ during strong breakout trends.
* **Leakage Risk**: Zero.

### `bb_bandwidth`
* **Formula**: $\text{Bandwidth}_t = \frac{\text{Upper}_t - \text{Lower}_t}{\text{Middle}_t} = \frac{4 \cdot \sigma_{20}(t)}{\text{SMA}_{20}(t)}$
* **Inputs**: `bb_upper`, `bb_lower`, `bb_middle`
* **Lookback**: 20 sessions
* **Availability**: End of session $t$
* **Interpretation**: Volatility compression / expansion indicator (detects volatility squeezes).
* **Limitations**: Does not indicate trend direction, only volatility magnitude.
* **Leakage Risk**: Zero.

---

## 4. Momentum & Oscillator Features

### `rsi_14`
* **Formula**:
  - $\Delta C_t = C_t - C_{t-1}$
  - $\text{Gain}_t = \max(\Delta C_t, 0), \quad \text{Loss}_t = \max(-\Delta C_t, 0)$
  - $\text{AvgGain}_t = \text{WilderEMA}_{14}(\text{Gain}), \quad \text{AvgLoss}_t = \text{WilderEMA}_{14}(\text{Loss})$
  - $\text{RS}_t = \frac{\text{AvgGain}_t}{\text{AvgLoss}_t}, \quad \text{RSI}_t = 100 - \frac{100}{1 + \text{RS}_t}$
* **Inputs**: `close`
* **Lookback**: 14 sessions
* **Availability**: End of session $t$
* **Interpretation**: Momentum oscillator bounded in $[0, 100]$. ($> 70$ overbought, $< 30$ oversold).
* **Limitations**: Can stay overbought/oversold for extended periods during strong macro trends.
* **Leakage Risk**: Zero (uses trailing Wilder EMA smoothing with $\alpha = 1/14$).

### `macd_line`, `macd_signal`, `macd_hist`
* **Formula**:
  - $\text{MACD}_t = \text{EMA}_{12}(t) - \text{EMA}_{26}(t)$
  - $\text{Signal}_t = \text{EMA}_9(\text{MACD}_t)$
  - $\text{Hist}_t = \text{MACD}_t - \text{Signal}_t$
* **Inputs**: `close`
* **Lookback**: 26 sessions (slow EMA) + 9 sessions (signal)
* **Availability**: End of session $t$
* **Interpretation**: Trend-following momentum oscillator. Crossovers signal acceleration.
* **Limitations**: Absolute point values grow proportionally with index price level.
* **Leakage Risk**: Zero.

---

## 5. Volatility Features

### `vol_realized_20d` / `vol_realized_30d`
* **Formula**: $\sigma_k(t) = \sqrt{\frac{1}{k-1} \sum_{i=0}^{k-1} (r_{t-i} - \bar{r})^2}$
* **Inputs**: `log_return_1d`
* **Lookback**: 20 / 30 sessions
* **Availability**: End of session $t$
* **Interpretation**: Daily sample standard deviation of returns.
* **Limitations**: Sample estimate sensitive to single extreme outliers in window.
* **Leakage Risk**: Zero.

### `vol_annualized_20d` / `vol_annualized_30d`
* **Formula**: $\sigma_{\text{ann}}(t) = \sigma_{\text{daily}}(t) \times \sqrt{252}$
* **Inputs**: `log_return_1d`
* **Lookback**: 20 / 30 sessions
* **Availability**: End of session $t$
* **Interpretation**: Annualized volatility percentage (comparable to VIX).
* **Limitations**: Assumes i.i.d. daily returns with 252 trading days/year.
* **Leakage Risk**: Zero.

### `vol_ewma_annualized`
* **Formula**: $\sigma^2_t = 0.94 \cdot \sigma^2_{t-1} + 0.06 \cdot r_t^2, \quad \sigma_{\text{ann}} = \sqrt{252 \cdot \sigma^2_t}$
* **Inputs**: `log_return_1d`
* **Lookback**: Exponential memory (effective span ~32 sessions)
* **Availability**: End of session $t$
* **Interpretation**: Responsive volatility estimate prioritizing recent shocks (RiskMetrics convention).
* **Limitations**: Decay parameter $\lambda=0.94$ is fixed rather than dynamically calibrated.
* **Leakage Risk**: Zero.

### `vol_parkinson_20d`
* **Formula**: $\sigma_{\text{Parkinson}} = \sqrt{\frac{1}{4 \ln 2 \cdot k} \sum_{i=0}^{k-1} \left(\ln \frac{H_{t-i}}{L_{t-i}}\right)^2} \times \sqrt{252}$
* **Inputs**: `high`, `low`
* **Lookback**: 20 sessions
* **Availability**: End of session $t$
* **Interpretation**: Range-based volatility estimator capturing intraday price dispersion.
* **Limitations**: Underestimates volatility if trading includes overnight jumps between sessions.
* **Leakage Risk**: Zero.

### `atr_14` / `natr_14`
* **Formula**:
  - $\text{TR}_t = \max(H_t - L_t, |H_t - C_{t-1}|, |L_t - C_{t-1}|)$
  - $\text{ATR}_{14}(t) = \text{WilderEMA}_{14}(\text{TR}_t)$
  - $\text{NATR}_{14}(t) = \frac{\text{ATR}_{14}(t)}{C_t} \times 100\%$
* **Inputs**: `high`, `low`, `close`
* **Lookback**: 14 sessions
* **Availability**: End of session $t$
* **Interpretation**: Absolute (`atr_14`) and percentage (`natr_14`) price range expected per session.
* **Limitations**: Measures price range, not directional trend.
* **Leakage Risk**: Zero.

---

## 6. Volume Features

### `vol_sma_20` / `vol_ratio_20`
* **Formula**:
  - $\text{VolSMA}_{20}(t) = \frac{1}{20} \sum_{i=0}^{19} V_{t-i}$
  - $\text{VolRatio}_{20}(t) = \frac{V_t}{\text{VolSMA}_{20}(t)}$
* **Inputs**: `volume`
* **Lookback**: 20 sessions
* **Availability**: End of session $t$
* **Interpretation**: Relative volume intensity ($> 1.0$ indicates higher than average participation).
* **Limitations**: Volume fluctuates heavily on holiday weeks and rollover periods.
* **Leakage Risk**: Zero.

---

## 7. Baseline Trading Signals

### `bb_signal`
* **Formula**:
  $$\text{bb\_signal}_t = \begin{cases} +1 & \text{if } C_t < \text{LowerBand}_t \\ -1 & \text{if } C_t > \text{UpperBand}_t \\ 0 & \text{otherwise} \end{cases}$$
* **Inputs**: `close`, `bb_lower`, `bb_upper`
* **Availability**: End of session $t$ (17:00 ET)
* **Execution**: Executable at `open[t+1]` via `bb_execution_signal`

### `bb_execution_signal`
* **Formula**: $\text{bb\_execution\_signal}_t = \text{bb\_signal}_{t-1}$
* **Interpretation**: The exact position held/entered at the open of session $t$.
* **Leakage Guarantee**: Shifted by exactly $+1$ bar so decision at $t-1$ executes at $t$.
