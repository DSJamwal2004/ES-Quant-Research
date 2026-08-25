# Data Contract — ES Futures Canonical Dataset

## Version

- Document version: 1.1.0
- Stage: 1.5 (Data Acquisition & Forensics Completed)
- Status: **VERIFIED** — Updated with real FirstRate Data and Databento field specifications.

---

## Purpose

This document defines the **canonical internal schema** for ES (E-mini S&P 500 Futures) daily and intraday data used in ES-Quant-Research. It establishes:

1. What fields are delivered by vendor datasets (FirstRate Data & Databento)
2. Exact deterministic transformation rules from raw vendor schemas to canonical research schema
3. Quality gates and validation rules enforced before data enters `data/processed/`
4. Distinction between raw immutable storage and derived canonical datasets

This contract governs all data entering `data/processed/`. Raw data in `data/raw/` is preserved as-is.

---

## Canonical Internal Research Schema

The canonical schema represents clean, typed, timezone-aware market observations for ES futures research.

| Field | Required | Source | Internal Type | Timezone | Unit | Validation Rule |
|---|---|---|---|---|---|---|
| `timestamp` | ✅ Required | Vendor | `datetime64[ns, America/New_York]` | America/New_York | — | Unique, ascending, non-null, trading-day aligned |
| `open` | ✅ Required | Vendor | `float64` | — | Index points ($0.25 tick) | > 0, non-null, finite, high ≥ open ≥ low |
| `high` | ✅ Required | Vendor | `float64` | — | Index points ($0.25 tick) | > 0, non-null, finite, high ≥ open, high ≥ close, high ≥ low |
| `low` | ✅ Required | Vendor | `float64` | — | Index points ($0.25 tick) | > 0, non-null, finite, low ≤ open, low ≤ close, low ≤ high |
| `close` | ✅ Required | Vendor | `float64` | — | Index points ($0.25 tick) | > 0, non-null, finite, high ≥ close ≥ low (CME Settlement) |
| `volume` | ⚠️ Expected | Vendor | `int64` | — | Contracts | ≥ 0, non-null; WARNING if absent |
| `open_interest` | 🔵 Optional | Vendor | `int64` | — | Contracts | ≥ 0 if present (published T+1 by CME) |
| `contract` | 🔵 Optional | Vendor | `str` | — | — | CME ticker (e.g. `ESH24`, `ESM24`, `ES1!`) |

---

## ES Contract Specification

| Attribute | Value |
|---|---|
| Exchange | CME (Chicago Mercantile Exchange) |
| Bloomberg ticker | `ES1!` (continuous) / `ESH24`, `ESM24`, `ESU24`, `ESZ24` (quarterly) |
| Contract multiplier | $50.00 per index point |
| Tick size | 0.25 index points ($12.50 per tick per contract) |
| Trading hours | CME Globex: Sunday 18:00 to Friday 17:00 ET (Daily break: 17:00–18:00 ET) |
| Settlement | Cash settled to S&P 500 Index special opening quotation (SOQ) on 3rd Friday |
| Quarterly expiry cycle | March (H), June (M), September (U), December (Z) |

---

## Verified Vendor Field Mappings

### 1. FirstRate Data (Primary Provider)

Verified against official FirstRate ES dataset sample (`data/raw/firstrate/`):

| Vendor Column | Vendor Format | Internal Column | Transformation Rule |
|---|---|---|---|
| `timestamp` | `YYYY-MM-DD` (1D) or `YYYY-MM-DD HH:MM:SS` (intraday) | `timestamp` | Parse string to `datetime64[ns]`, localise as `America/New_York` |
| `open` | Float (e.g. `7776.75`) | `open` | Direct cast to `float64` |
| `high` | Float (e.g. `7798.00`) | `high` | Direct cast to `float64` |
| `low` | Float (e.g. `7763.00`) | `low` | Direct cast to `float64` |
| `close` | Float (e.g. `7776.75`) | `close` | Direct cast to `float64` (represents CME Official Settlement Price on 1D) |
| `volume` | Integer (e.g. `923190`) | `volume` | Direct cast to `int64` (CME Total Cleared Volume on 1D) |
| `open interest` | Integer (e.g. `2069808`) | `open_interest` | Strip space, cast to `int64` (0 on latest date prior to clearing run) |

### 2. Databento (Validation Provider)

Verified against Databento CME Globex MDP 3.0 (`GLBX.MDP3`):

| Vendor Field | Vendor Format | Internal Column | Transformation Rule |
|---|---|---|---|
| `ts_event` | Nanosecond UNIX epoch integer (UTC) | `timestamp` | Parse nanosecond timestamp in UTC, convert timezone to `America/New_York` |
| `open` | Fixed-precision int nanounits | `open` | Divide by $10^9$ if `int64` > 1e6; else direct `float64` |
| `high` | Fixed-precision int nanounits | `high` | Divide by $10^9$ if `int64` > 1e6; else direct `float64` |
| `low` | Fixed-precision int nanounits | `low` | Divide by $10^9$ if `int64` > 1e6; else direct `float64` |
| `close` | Fixed-precision int nanounits | `close` | Divide by $10^9$ if `int64` > 1e6; else direct `float64` |
| `volume` | Integer | `volume` | Direct cast to `int64` |

---

## Continuous Contract Adjustment Decision

| Variant | Methodology | Recommendation for Research |
|---|---|---|
| **Ratio-Adjusted** | Multiplies historical prices by $(P_{\text{new}} / P_{\text{old}})$ across rolls | **RECOMMENDED FOR ML & TECHNICAL FEATURES** (preserves % returns, avoids negative prices) |
| **Absolute-Adjusted** | Adds $(P_{\text{new}} - P_{\text{old}})$ shift across rolls | Useful for dollar-denominated fixed P&L calculation; risks distortion over 18-year horizon |
| **Unadjusted** | Raw front-month prices without adjustment | Required for roll analysis and realistic execution price levels |

---

## Quality Gates Enforced by `src/data/validation.py`

1. **Required columns present**: `timestamp, open, high, low, close`
2. **Duplicate timestamps**: Zero duplicate timestamps permitted
3. **Time order**: Strictly monotonic ascending by timestamp
4. **Missing prices**: 0 nulls permitted in OHLC
5. **OHLC consistency**: `high >= open`, `high >= close`, `low <= open`, `low <= close`, `high >= low`
6. **Non-positive prices**: Zero or negative price values strictly forbidden
7. **Negative volume**: Volume < 0 strictly forbidden
8. **Infinite values**: `inf` or `-inf` strictly forbidden
9. **Time gaps**: Gaps > 14 calendar days flagged for manual review
