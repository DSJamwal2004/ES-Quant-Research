# ES-Quant-Research — Stage 3C: ALFRED Macroeconomic Data Audit

## Executive Summary

Stage 3C integrates point-in-time macroeconomic information using **ALFRED** (ArchivaL Federal Reserve Economic Data, Federal Reserve Bank of St. Louis) to evaluate whether macroeconomic state variables provide incremental predictive and economic value beyond technical indicators alone.

---

## 1. Selected Macroeconomic Series

To avoid feature bloat and preserve high economic interpretability, the macro feature set is restricted to three core variables:

| Series ID | Description | Source Provider | Frequency | Observation Semantics | Economic Role |
|---|---|---|---|---|---|
| **`T10Y2Y`** | 10-Year Treasury Yield Minus 2-Year Treasury Yield | Federal Reserve Board / US Treasury | Daily (Business Days) | Market yield spread at 16:30 ET | Yield curve slope, recession indicator, term premium |
| **`DFF`** | Effective Federal Funds Rate | Federal Reserve Bank of New York | Daily (7-day calendar) | Volume-weighted overnight rate | Monetary policy stance, short-term liquidity cost |
| **`VIXCLS`** | CBOE Volatility Index | Chicago Board Options Exchange (CBOE) | Daily | 30-day S&P 500 implied volatility | Market fear, implied volatility regime, tail risk |

---

## 2. Release & Vintage Semantics (Point-in-Time Integrity)

### Market Yields (`T10Y2Y` and `VIXCLS`)
* Daily closing prices/yields are calculated and published by 16:30 ET on trading day $t$.
* **Availability**: Fully available at the model decision cutoff of $\text{Close}[t]$ (17:00 ET).
* **Revision Policy**: Market yields are definitive market transactions and are not subject to backward statistical revisions.

### Effective Federal Funds Rate (`DFF`)
* The Federal Reserve Bank of New York calculates and publishes the Effective Federal Funds Rate for trading day $t$ on the **morning of $t+1$ at 09:00 ET**.
* **Anti-Leakage Rule**: When evaluating the model at $\text{Close}[t]$, the current day's rate ($\text{DFF}_t$) is not yet public.
* **Implementation**: The feature engine strictly uses **$\text{DFF}_{t-1}$** (a mandatory 1-day publication lag), ensuring 100% point-in-time causality.

---

## 3. Dataset Verification & Checksum
* **Output File**: `data/processed/es_macro_features_full.parquet` (123,221 bytes, 11 columns, 4,375 rows).
* **Date Range**: `2009-05-01` to `2026-08-25` (0 unhandled gaps).
* **Checksum (SHA-256)**: `cf5a6db859669edfb5688c4910bee5cbc4eea7014e1da0af6d6e5b5a91bad2f8`.
