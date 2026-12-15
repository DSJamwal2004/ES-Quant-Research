# QUANTITATIVE_AUDIT.md

Audit of every mathematical and statistical implementation in `src/`, plus the way scripts combine them.
Severity: **C**ritical / **H**igh / **M**edium / **L**ow. Status: Confirmed or Suspected.

## 1. Libraries in use

NumPy, pandas, SciPy, scikit-learn (RandomForest, LogisticRegression, SimpleImputer, Pipeline, calibration) and XGBoost (Protocol 1.0 experiments). Polars and DuckDB are declared but unused in `src/`. There are no statsmodels, TA-Lib or deep-learning frameworks. Indicators are implemented by hand in pandas.

## 2. Component-by-component verdict

| Component | File | Verdict |
|---|---|---|
| Simple/log returns | `features/returns.py` | Correct. |
| SMA, EMA, Bollinger, RSI (Wilder), MACD | `features/technical.py` | Correct trailing definitions. Tested on fixtures. |
| Rolling std, EWMA vol (λ=0.94), ATR | `features/volatility.py` | Correct. Annualisation √252. |
| Tier-A feature set | `features/tier_a.py` | Causal: every input is known at Close[t]. No look-ahead found. |
| Donchian breakout | `strategy/donchian.py` | Correct: channel uses `rolling(L).max().shift(1)`. Execution is shifted 1 bar. |
| Triple-barrier meta-labels | `labeling/triple_barrier.py` | Timing contract correct (entry Open[t+1], σ at t, horizon counted from entry, stop-first on ambiguous bars). **M-1:** stop fills at the barrier even when the bar opens through it (optimistic on gaps). |
| Purged K-fold | `validation/purged_cv.py` | Reasonable. Not used by the Protocol 2 holdout pipeline. **M-2:** no purge at the Train→Dev boundary. |
| Position sizing | `risk/sizing.py` | Formula correct: N = (C·σ*) / (P·50·σ_ann). **M-4:** `round()` can exceed the target vol (docstring says "conservative"). Slippage hard-coded. |
| Performance metrics | `evaluation/metrics.py`, `backtesting/engine.py` | **Defective** (details below). |
| Frozen RF meta-model | `models/frozen_model.py` | Hyper-parameters sensible for small N. **M-3:** silent column-order fallback. |
| Bootstrap CIs | stage scripts | i.i.d. resampling of overlapping, serially dependent trades. Run on N=2 in the holdout (meaningless). |

## 3. Metric defects (Confirmed)

1. **Drawdown omits initial equity (H-1).**
   ```
   equity = cumprod(1+r); peak = maximum.accumulate(equity)
   ```
   For r = [−0.02, +0.01] this reports MaxDD = 0, but the true value is 2%. The fix is to prepend 1.0 before taking the running maximum.
2. **Sortino fabricated (H-2).** When there are no losing trades, `sortino = sharpe * 1.5`. The fix: Sortino is undefined (`None`) when downside deviation is 0.
3. **Sentinel values (H-3).** Profit factor is 100.0 or ~1e9 with no losers, and 1.0 with no trades. Sharpe, Sortino and Calmar are 0.0 when undefined. The fix: return `None` and show "n/a — reason" in the UI.
4. **Two engines (H-4).** `evaluation/metrics.py` and `backtesting/engine.py` disagree on:
   - the fallback reference price (4,500 vs 3,000),
   - the Sortino formula (std of negatives only vs std of `min(0,r)`),
   - the year floor (1/252 vs 0.1).
5. **Not a portfolio Sharpe (H-5).** The code computes:
   ```
   Sharpe := CAGR(trade-compounded) / (std(trade r) · √(trades/yr))
   ```
   This mixes a geometric numerator with an arithmetic per-trade dispersion. It ignores idle cash periods and the leverage implied by 1–2 contracts on $100k. It also omits the risk-free rate. It is a **trade-sequence return/risk ratio**, not a Sharpe ratio.

## 4. Backtest-design issues

- **Overlapping trades (H-6).** Every Donchian signal day spawns an independent event, even while a previous event is still open. A tradable single-position system would skip those signals or pyramid explicitly.
- **No daily mark-to-market.** Open-trade drawdowns between entry and exit are invisible.
- **Costs as a % of price.** Costs are applied as `$cost / (price·50)` per *unit* of price return, independent of contracts. This is acceptable only when equity equals one contract's notional.
- **Benchmark.** There is no buy-and-hold or cash benchmark on the same equity basis.

## 5. Validation-design issues

- **C-3:** the "2020–2026 lifecycle OOS" pools Dev (used for selection) with Val and Holdout.
- Strategy *selection* (Stage 4A: 5 candidates, lookback sweep) and threshold selection both use Dev. Only Val and Holdout are clean.
- Holdout N=2 executed trades. No statistical claim is possible, and the project correctly says "inconclusive".
- **Because the data is synthetic (C-1), no result in `experiments/` is evidence about ES.** The pipeline logic can still be validated on synthetic data **with known ground truth**, and that is how the new tests use it.

## 6. Corrected conventions (implemented in `src/evaluation/performance.py`)

All portfolio metrics are computed on a **daily mark-to-market equity curve** E_t (USD):

| Metric | Definition |
|---|---|
| Daily return | r_t = E_t / E_{t−1} − 1 |
| Total return | E_T / E_0 − 1 |
| CAGR | (E_T/E_0)^(252/N) − 1, with N = number of daily returns. Undefined if N < 2 or E_T ≤ 0. |
| Annualised vol | std(r, ddof=1)·√252. Undefined if N < 2. |
| Sharpe | mean(r − r_f/252) / std(r, ddof=1) · √252. r_f is configurable, default 0 (documented). Undefined if std = 0 or N < 2. |
| Sortino | mean(r − r_f/252) / DD · √252, with downside deviation DD = √(mean(min(0, r − r_f/252)²)) over **all** N observations. Undefined if DD = 0. |
| Max drawdown | max_t (1 − E_t / max_{s≤t} E_s), **including E_0**. |
| Calmar | CAGR / MaxDD. Undefined if MaxDD = 0. |
| Exposure | fraction of sessions with a non-zero position. |
| Turnover | contracts traded × notional / mean equity, annualised. |
| Trade stats | win rate, profit factor (undefined with no losers), average and median trade P&L (USD and bps of entry notional), average holding bars. |
| Benchmark | buy-and-hold ES at constant 1× notional equal to initial equity (daily close-to-close). Reports correlation, beta and alpha (annualised intercept). |

Each undefined value is returned as `None` together with a machine-readable reason.

## 7. Tests added

The new tests use reference values computed by hand or with independent formulas, and synthetic paths with known outcomes. See `tests/test_performance.py` and `tests/test_portfolio_backtest.py`, and TEST_REPORT.md.
