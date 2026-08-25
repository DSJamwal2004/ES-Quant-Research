# Databento Data Audit — E-mini S&P 500 Futures (ES)

## Executive Summary

- **Provider**: Databento (https://databento.com)
- **Dataset**: `GLBX.MDP3` (CME Globex MDP 3.0 direct raw market feed)
- **Primary Research Role**: **Independent Validation Provider**
- **SDK Tested**: `databento` v0.84.0 on Python 3.14.0 (Windows 10 x64) — **Verified Compatible**
- **Supported Schemas**: `ohlcv-1d`, `ohlcv-1h`, `ohlcv-1m`, `mbp-1`, `mbp-10`, `mbo` (Market-By-Order tick level)
- **Status**: SDK installed and provider adapter implemented (`src/data/providers/databento.py`). Credentials managed via `.env` (`DATABENTO_API_KEY`).

---

## 1. Specifications & Architecture

### Databento Feed Properties

| Attribute | Specification | Notes for Quantitative Research |
|---|---|---|
| **Exchange Feed** | CME Globex MDP 3.0 | Direct raw binary capture from CME Aurora Co-lo data centre |
| **Dataset Code** | `GLBX.MDP3` | Covers all CME Globex futures and options |
| **Symbology** | `ES.c.0` (Lead month), `ES.n.0` (Open interest active), or raw symbols (e.g. `ESU6`, `ESZ6`) | Built-in roll rules or custom contract selection |
| **Encoding / Storage** | DBN (Databento Binary Encoding) / Parquet / CSV | Highly compressed streaming binary format |
| **Timestamps** | Nanosecond Unix Epoch (`ts_event`, `ts_recv`, `ts_in_delta`) in **UTC** | Must convert UTC to `America/New_York` for US session alignment |
| **Price Precision** | Fixed-precision integer nanounits (e.g. 7776750000000 = $7,776.75) | Must divide by $10^9$ when reading raw DBN integers |
| **Volume Units** | Integer contracts traded in interval | Electronic lit matching engine volume |
| **Open Interest** | Published via separate `statistics` schema (clearing records) | Not embedded in standard OHLCV stream |

---

## 2. Python 3.14 Compatibility & Integration

The Databento official SDK was verified and installed in the `.venv` environment:

```text
Package: databento 0.84.0
Dependencies: databento-dbn 0.67.0, zstandard 0.25.0, aiohttp 3.14.3
Python Version: 3.14.0 (win_amd64)
Status: [OK] Clean installation, zero compiler or wheel issues
```

The adapter module `src/data/providers/databento.py` provides:
1. **`download()`**: Streams historical data via `client.timeseries.get_range()` and persists raw `.dbn` files to `data/raw/databento/`.
2. **`load()`**: Automatically reads `.dbn` or `.csv` files via `DBNStore`, handles nanosecond timestamp conversions, rescales price integers, and outputs the canonical research DataFrame.
3. **`validate()`**: Executes `src.data.validation.validate_ohlcv` quality checks.

---

## 3. Comparison Matrix: Databento vs. FirstRate Data

| Feature | FirstRate Data | Databento (`GLBX.MDP3`) | Research Implication |
|---|---|---|---|
| **Primary Focus** | Daily & Intraday Bars for backtesting | Tick-level, Order Book (MBO/MBP), and Bar Data | FirstRate is optimised for bar backtesting; Databento for microstructure/execution |
| **History Length** | 18+ Years (Jan 2008 – Present) | 2018 – Present (CME MDP 3.0 archive) | FirstRate covers 2008 GFC; Databento covers recent regimes |
| **Continuous Series** | 3 pre-built variants (Unadjusted, Absolute, Ratio) | Built-in rank continuous (`ES.c.0`, `ES.c.1`) | FirstRate provides pre-calculated mathematical adjustments |
| **Price Format** | Standard decimal float ($0.25 tick) | Integer nanounits ($10^{-9}$) | Databento requires 1e9 division |
| **Timestamp Timezone** | US Eastern Time (`America/New_York`) | UTC Nanoseconds | Databento requires timezone localization |
| **Settlement Price** | Included in Daily Close | Last trade price in OHLCV bar; settlement in `statistics` | FirstRate 1D close is CME official settlement |
| **Open Interest** | Included in 1D CSV | Separate stream | FirstRate daily includes OI directly |
| **Pricing Model** | Flat one-time license (~$150–$300 for full history) | Usage-based pay-per-GB (~$0.02–$0.10/GB or subscription) | FirstRate is vastly cheaper for 18-year daily/intraday research |

---

## 4. Strengths & Limitations

### Strengths
- **Unrivalled Granularity**: Nanosecond precision with full L3 order book (MBO), allowing microsecond-level execution simulation if needed.
- **Direct Exchange Provenance**: Raw PCAP capture from CME matching engine ensures 100% fidelity with real market events.
- **Flexible API**: Clean, modern Python SDK with native streaming and batch export capabilities.

### Limitations
- **Cost for Bulk Long-Horizon History**: Downloading 18 years of intraday or tick data on pay-as-you-go would be cost-prohibitive compared to flat-fee bar data.
- **Shorter Historical Range**: Standard historical archives typically begin in 2018 for MDP 3.0, missing the 2008 Financial Crisis and 2011/2015 volatility regimes.
- **Complex Adjustments**: Does not provide out-of-the-box ratio-adjusted continuous series for 18-year macro backtesting.

---

## 5. Audit Verdict & Role in ES-Quant-Research

**ROLE: SECONDARY VALIDATION & MICROSTRUCTURE CROSS-CHECK**  
Databento is ideal as a high-precision validation benchmark to cross-check FirstRate bar prices, verify roll dates, and validate execution assumptions over sample periods. It should NOT be the primary data store for the full 2008–2026 daily macro research pipeline.
