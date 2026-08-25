# FirstRate Data Audit — E-mini S&P 500 Futures (ES)

## Executive Summary

- **Provider**: FirstRate Data (https://firstratedata.com)
- **Product**: Historical Intraday & Daily E-Mini S&P 500 Futures (CME) (ES) Data
- **Sample Files Audited**:
  - `ES_1day_sample.csv` (11 rows, daily bars with open interest)
  - `ES_1hour_sample.csv` (254 rows, 1-hour bars)
  - `ES_30min_sample.csv` (508 rows, 30-minute bars)
  - `ES_5min_sample.csv` (3,043 rows, 5-minute bars)
  - `ES_1min_sample.csv` (15,212 rows, 1-minute bars)
  - `_readme_documentation.txt` (vendor documentation)
- **Date Range of Sample**: 2026-08-09 18:00:00 ET to 2026-08-24 18:33:00 ET
- **Validation Status**: **PASSED [OK]** across all 5 sample files (0 structural errors, 0 consistency violations).

---

## 1. File & Schema Specifications

### Raw File Inventory

| Filename | Size (Bytes) | Rows | Columns (Raw) | Checksum (SHA-256) |
|---|---|---|---|---|
| `ES_1day_sample.csv` | 673 | 11 | `timestamp,open,high,low,close,volume,open interest` | `fcfffd4f86f3ab7e20ecbc92ee24a496b864d436e8b28f804791eebe4baaa7b5` |
| `ES_1hour_sample.csv` | 14,416 | 254 | `timestamp,open,high,low,close,volume` | `ad37e59e25ea257007e997f6c31165e317c24f6f9fcab476f4e1f744e83c0766` |
| `ES_30min_sample.csv` | 28,689 | 508 | `timestamp,open,high,low,close,volume` | `4ca61e3c76af44f76ca096bc7c3e5a5ea285f5249e0c5e3d1f11c750bca8cb6f` |
| `ES_5min_sample.csv` | 169,120 | 3,043 | `timestamp,open,high,low,close,volume` | `2117cf4e49e184d435f3dfd68a2bf6e1919dcba05272a818c39ec3cbdb243b71` |
| `ES_1min_sample.csv` | 837,989 | 15,212 | `timestamp,open,high,low,close,volume` | `e95332ce57b0a87588e7b3cfda298711818274719a622c1db457dc5567bc4795` |

### Column Definitions & Data Types

| Raw Column | Type | Nullable | Units / Precision | Description |
|---|---|---|---|---|
| `timestamp` | String (`YYYY-MM-DD` for 1D, `YYYY-MM-DD HH:MM:SS` for intraday) | No | US Eastern Time (America/New_York) | Period start timestamp |
| `open` | Float64 | No | Index points ($0.25 tick) | Opening price of bar |
| `high` | Float64 | No | Index points ($0.25 tick) | Highest price during bar |
| `low` | Float64 | No | Index points ($0.25 tick) | Lowest price during bar |
| `close` | Float64 | No | Index points ($0.25 tick) | Daily CME Settlement (1D) or bar closing trade (intraday) |
| `volume` | Int64 | No | Contracts traded | CME cleared volume (1D) or electronic trade volume (intraday) |
| `open interest` | Int64 | Optional (1D only) | Contracts | CME total open interest (published T+1) |

---

## 2. Forensic Session & Microstructure Analysis

### Trading Hours & Timestamp Alignment

Forensic cross-examination of 1-minute bars reveals:
1. **Trading Session**: Follows the **CME Globex Schedule** in US Eastern Time.
   - Sunday opening: 18:00:00 ET (360 bars from 18:00 to 23:59:00).
   - Monday–Thursday: Full 23-hour session (00:00:00 to 16:59:00 + 18:00:00 to 23:59:00).
   - Daily maintenance break: 17:00:00 to 17:59:59 ET (zero bars, correctly omitted).
   - Friday close: 17:00:00 ET (16:59:00 last bar).
2. **Zero-Volume Filtering**: FirstRate explicitly omits bars with zero trading volume. Over active trading hours (09:30–16:00 ET), bars are 100% continuous with zero missing minutes.

### Intraday vs. Daily Consistency Check

We aggregated the 15,212 1-minute bars across each 23-hour Globex trade date (18:00 prior day to 17:00 trade date) and compared them directly against the `ES_1day_sample.csv` rows:

| Date | 1D Open | 1M Globex Open | Match? | 1D High | 1M Globex High | Match? | 1D Low | 1M Globex Low | Match? | 1D Close | 1M 16:59 Close | Diff (Pts) | 1D Volume | 1M Volume Sum |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **2026-08-10** | 7776.75 | 7776.75 | **Exact** | 7798.00 | 7798.00 | **Exact** | 7763.00 | 7763.00 | **Exact** | 7776.75 | 7777.25 | -0.50 | 923,190 | 864,855 |
| **2026-08-11** | 7778.25 | 7778.25 | **Exact** | 7796.00 | 7796.00 | **Exact** | 7738.00 | 7738.00 | **Exact** | 7747.50 | 7753.25 | -5.75 | 1,010,336 | 946,959 |
| **2026-08-12** | 7756.00 | 7756.00 | **Exact** | 7794.00 | 7794.00 | **Exact** | 7748.50 | 7748.50 | **Exact** | 7770.50 | 7766.75 | +3.75 | 944,743 | 891,051 |
| **2026-08-13** | 7770.00 | 7770.00 | **Exact** | 7838.50 | 7838.50 | **Exact** | 7764.25 | 7764.25 | **Exact** | 7822.50 | 7825.25 | -2.75 | 1,106,913 | 1,036,184 |
| **2026-08-14** | 7825.00 | 7825.00 | **Exact** | 7831.75 | 7831.75 | **Exact** | 7796.50 | 7796.50 | **Exact** | 7805.00 | 7802.50 | +2.50 | 917,625 | 837,901 |
| **2026-08-17** | 7809.25 | 7809.25 | **Exact** | 7824.50 | 7824.50 | **Exact** | 7763.50 | 7763.50 | **Exact** | 7768.75 | 7765.50 | +3.25 | 992,564 | 933,282 |
| **2026-08-18** | 7766.00 | 7766.00 | **Exact** | 7770.50 | 7770.50 | **Exact** | 7710.25 | 7710.25 | **Exact** | 7714.00 | 7713.25 | +0.75 | 1,277,258 | 1,216,448 |
| **2026-08-19** | 7714.00 | 7714.00 | **Exact** | 7764.75 | 7764.75 | **Exact** | 7698.25 | 7698.25 | **Exact** | 7729.00 | 7730.50 | -1.50 | 1,437,865 | 1,380,531 |
| **2026-08-20** | 7733.00 | 7733.00 | **Exact** | 7746.50 | 7746.50 | **Exact** | 7657.75 | 7657.75 | **Exact** | 7662.50 | 7667.75 | -5.25 | 1,468,662 | 1,401,609 |
| **2026-08-21** | 7669.00 | 7669.00 | **Exact** | 7714.00 | 7714.00 | **Exact** | 7661.25 | 7661.25 | **Exact** | 7691.25 | 7687.75 | +3.50 | 1,194,104 | 1,121,230 |

### Key Findings from Aggregation:
1. **Open, High, Low**: **100.0% exact match** across all trading days. FirstRate daily OHLC represents the full 23-hour CME Globex session.
2. **Close Price**: The daily close is the **CME Official Daily Settlement Price** (calculated by CME in the 16:14:30–16:15:00 ET window), differing from the last trade price at 16:59 by an average of $\pm 3.1$ index points. This is standard in professional futures research.
3. **Volume**: The daily volume is the **CME Official Cleared Volume**, which exceeds electronic lit order book volume by ~50,000–80,000 contracts/day (due to block trades, EFRPs, and Basis Trades on Close / BTIC cleared post-session).

---

## 3. Product Offerings & Continuous Series Construction

According to official vendor documentation (`_readme_documentation.txt` and price adjustment documentation):

1. **Individual Contracts**: FirstRate supplies individual quarterly contract files (e.g. `ESH08` through `ESZ26`) in 1-day and 1-min resolutions.
2. **Continuous Series Formats**:
   - **Unadjusted**: Raw chained front-month contracts with raw market prices (contains price roll jumps).
   - **Absolute-Adjusted (Panama Canal / Difference)**: Shifts historical price series by adding/subtracting the price spread $(P_{\text{new}} - P_{\text{old}})$ at roll date. Preserves absolute dollar price changes.
   - **Ratio-Adjusted (Multiplicative / Proportional)**: Scales prior history by the price ratio $(P_{\text{new}} / P_{\text{old}})$ at roll date. Preserves percentage returns and avoids negative prices.
3. **Roll Timing**: Rollover occurs at **midnight EST (00:00)** prior to contract expiry, based on volume liquidity migration rules.
4. **Historical Coverage**: January 2008 to present (over 18 years of continuous 1-day and 1-minute bars).

---

## 4. Strengths & Limitations

### Strengths
- **Cleanliness**: 0 nulls, 0 formatting errors, valid tick sizes (0.25 index points), valid timestamps.
- **Microstructure Authenticity**: True 23-hour Globex session coverage with authentic CME settlement prices and open interest.
- **Multiple Series**: Delivers both individual contracts and 3 continuous adjustment methodologies.
- **Affordability & Simplicity**: Plain CSV format with simple file delivery; no complex API rate-limiting or recurring per-gigabyte streaming charges for static backtesting.

### Limitations
- **Level 1 Bar Data Only**: Does not provide market-by-order (MBO) order book depth or trade-by-trade tick sequences.
- **Daily Roll Schedule**: Roll rules are vendor-defined rather than user-customizable unless reconstructed from individual contract files.
- **Open Interest Resolution**: Open interest is only present in daily data (standard for CME clearing, but not available at intraday minute intervals).

---

## 5. Audit Verdict

**VERDICT: APPROVED FOR PRIMARY ES DATASET**  
FirstRate Data sample exhibits high data integrity, exact alignment with CME exchange session specifications, and complete compatibility with the `ES-Quant-Research` pipeline.
