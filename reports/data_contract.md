# Data Contract — ES Futures Canonical Dataset

## Version

- Document version: 1.0.0
- Stage: 0–1 (Data Acquisition Readiness)
- Status: **DRAFT** — fields subject to revision after first real data inspection

---

## Purpose

This document defines the **canonical internal schema** for ES (E-mini S&P 500 Futures) daily data used in ES-Quant-Research. It establishes:

1. What fields are expected from raw vendor data
2. How raw vendor fields map to the internal research schema
3. Validation rules each field must satisfy before entering the pipeline
4. What is required versus optional

This contract governs all data entering `data/processed/`. Raw data in `data/raw/` is preserved as-is.

---

## Canonical Internal Research Schema

The following table defines every field in the canonical ES daily dataset.

> All timestamps represent the **session close** time unless otherwise noted.

| Field | Required | Source | Internal Type | Timezone | Unit | Validation Rule |
|---|---|---|---|---|---|---|
| `timestamp` | ✅ Required | Vendor | `datetime64[ns, America/New_York]` | America/New_York | — | Unique, ascending, non-null, trading-day aligned |
| `open` | ✅ Required | Vendor | `float64` | — | Index points | > 0, non-null, finite, high ≥ open ≥ low |
| `high` | ✅ Required | Vendor | `float64` | — | Index points | > 0, non-null, finite, high ≥ open, high ≥ close, high ≥ low |
| `low` | ✅ Required | Vendor | `float64` | — | Index points | > 0, non-null, finite, low ≤ open, low ≤ close, low ≤ high |
| `close` | ✅ Required | Vendor | `float64` | — | Index points | > 0, non-null, finite, high ≥ close ≥ low |
| `volume` | ⚠️ Expected | Vendor | `int64` | — | Contracts | ≥ 0, non-null if present; WARNING if absent |
| `open_interest` | 🔵 Optional | Vendor | `int64` | — | Contracts | ≥ 0 if present |
| `contract` | 🔵 Optional | Vendor | `str` | — | — | CME ticker (e.g. ESH24, ESZ24) |

### Legend

| Symbol | Meaning |
|---|---|
| ✅ Required | Pipeline will reject data without this field |
| ⚠️ Expected | Warning issued if absent; pipeline may continue |
| 🔵 Optional | Included when available; not required for research |

---

## ES Contract Specification

| Attribute | Value |
|---|---|
| Exchange | CME (Chicago Mercantile Exchange) |
| Bloomberg ticker | ES1! (continuous) |
| Contract multiplier | $50 per index point |
| Tick size | 0.25 index points |
| Tick value | $12.50 per tick |
| Trading hours | CME Globex: Sunday–Friday 17:00–16:00 CT (23:00–22:00 ET) |
| Settlement | Cash settled to S&P 500 index |
| Quarterly expiry cycle | March (H), June (M), September (U), December (Z) |

> **Note:** Daily OHLCV data represents the **regular trading session** (09:30–16:00 ET) unless the vendor specifies otherwise. Verify with provider documentation before ingestion.

---

## Raw Vendor Data vs. Canonical Internal Schema

These are intentionally separate concepts.

### Raw vendor data

- Stored in `data/raw/` in original vendor format (CSV, ZIP, DBN, etc.)
- **Never modified in place** (see `reports/data_policy.md`)
- May use different column names, timezones, or units than the internal schema
- Stored with a sidecar metadata YAML file recording download date, checksum, and provenance

### Canonical internal schema

- The normalised form produced by the provider's `load()` method
- Stored in `data/processed/` as Apache Parquet (compressed, typed)
- Always uses the column names and types defined in this document
- Always uses `America/New_York` timestamps (or UTC with explicit note)
- Always passes the `validate_ohlcv()` quality gate before being written

---

## Vendor Field Mapping (TBD after first data inspection)

> ⚠️ The following mappings are **hypothetical** until actual vendor files have been inspected. Update this table after downloading the first real dataset.

### FirstRate (Primary Provider)

| Vendor Column | Internal Column | Transformation |
|---|---|---|
| TBD | `timestamp` | Parse to datetime, localise to `America/New_York` |
| TBD | `open` | Cast to float64 |
| TBD | `high` | Cast to float64 |
| TBD | `low` | Cast to float64 |
| TBD | `close` | Cast to float64 |
| TBD | `volume` | Cast to int64 |
| TBD | `open_interest` | Cast to int64 (if available) |

### Databento (Validation Provider)

| Vendor Column | Internal Column | Transformation |
|---|---|---|
| `ts_event` | `timestamp` | Nanosecond UTC → localise to `America/New_York` |
| `open` | `open` | Divide by 1e9 (Databento stores scaled integers) |
| `high` | `high` | Divide by 1e9 |
| `low` | `low` | Divide by 1e9 |
| `close` | `close` | Divide by 1e9 |
| `volume` | `volume` | Direct |

> **Note:** Databento price scaling must be confirmed against actual `.dbn` files.

---

## Continuous Contract Adjustment

ES futures expire quarterly. A continuous contract is formed by stitching together successive front-month contracts. The method of stitching matters enormously for strategy research.

| Adjustment Method | Description | Suitability |
|---|---|---|
| **Back-adjusted** (Panama Canal) | Shift historical prices backward at each roll to eliminate price gaps | ✅ Preferred for returns-based analysis |
| **Unadjusted** | Raw prices; gaps at rolls | ❌ Do not use for returns computation |
| **Ratio-adjusted** | Multiply historical prices by ratio at each roll | Acceptable alternative |

> **Decision:** Use **back-adjusted** continuous contracts for all research. Verify the adjustment method used by FirstRate before ingestion.

---

## Validation Module Reference

The data quality validation module is located at:

```
src/data/validation.py
```

The primary entry point is:

```python
from src.data.validation import validate_ohlcv
report = validate_ohlcv(df, source_label="firstrate")
report.print_summary()
if not report.passed:
    raise ValueError("Data failed validation")
```

### Quality gates enforced by `validate_ohlcv()`

1. Required columns present
2. No duplicate timestamps
3. Timestamps sorted ascending
4. No null values in OHLC columns
5. OHLC ordering: high ≥ open ≥ low, high ≥ close ≥ low, high ≥ low
6. No non-positive prices (zero or negative)
7. No negative volume
8. No infinite values in any numeric column
9. No gaps exceeding 14 calendar days (configurable)

---

## Open Questions (resolve at data ingestion)

- [ ] What exact column names does FirstRate use for daily ES data?
- [ ] Does FirstRate provide back-adjusted or unadjusted continuous contracts?
- [ ] Does FirstRate provide open interest in the daily dataset?
- [ ] What is the timezone of FirstRate timestamps (UTC, ET, or exchange local)?
- [ ] Does Databento's OHLCV-1D schema include open interest?
- [ ] Does the daily data represent RTH (09:30–16:00) or Globex (23:00–22:00)?
- [ ] What are the exact roll dates and adjustment factors used?

---

*This document must be updated whenever the first real ES dataset is ingested. Do not promote raw data assumptions to production code without verifying them against actual files.*
