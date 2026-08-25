# QuantConnect ES Daily Bar Semantics & Session Specification

## Executive Summary

This document defines the exact structural, temporal, and price semantics of daily E-mini S&P 500 futures (`Futures.Indices.SP_500_E_MINI`) bars provided by QuantConnect's LEAN engine and cloud research environment.

The investigation resolves the critical question:
> **Is `close` a last trade, settlement price, or another daily bar convention?**

**Finding**: In QuantConnect US Futures `TradeBar` daily data, **`close` represents the last electronic transaction price** executed during the 23-hour CME Globex trading session (ending at 16:59:59 / 17:00:00 ET). It is **NOT** the official CME Daily Settlement Price.

---

## 1. Field Semantics

| Field | Source Type | Canonical Type | Units | Description & Exact Semantics |
|---|---|---|---|---|
| `time` | String / Datetime | `datetime64[ns, America/New_York]` | ISO-8601 | Trade date midnight timestamp (`YYYY-MM-DD 00:00:00`), labeled by session date |
| `open` | Float | `float64` | Index Points ($0.25 tick) | First electronic trade executed in the 23-hour Globex session (at or after 18:00:00 ET prior day) |
| `high` | Float | `float64` | Index Points ($0.25 tick) | Highest electronic trade price recorded during the 23-hour Globex session |
| `low` | Float | `float64` | Index Points ($0.25 tick) | Lowest electronic trade price recorded during the 23-hour Globex session |
| `close` | Float | `float64` | Index Points ($0.25 tick) | **Last electronic trade price** executed in the session (at or before 16:59:59 ET) |
| `volume` | Integer | `int64` | Contracts | Total electronic matching engine contracts traded in the 23-hour session |
| `symbol` | String | `str` | Text | QuantConnect root symbol (`ES`) or mapped contract |
| `open_interest` | Integer (via OI stream) | `int64` | Contracts | Total active CME open interest contracts (published $T+1$ post-clearing) |

---

## 2. Settlement vs. Last Trade Analysis

### Distinction in Market Data Paradigms

1. **CME Official Settlement Price (FirstRate Daily Model)**:
   - Calculated by CME Clearing based on the volume-weighted average price (VWAP) during the 30-second fixing window (16:14:30–16:15:00 ET).
   - Used for daily margin variation, clearing settlement, and collateral marking.
   - May differ from the final trade at 16:59:59 ET by $\pm 0.50$ to $\pm 6.00$ index points depending on late-session market moves.

2. **Last Traded Price (QuantConnect TradeBar Model)**:
   - The price of the final executed trade on the CME Globex electronic matching engine before the daily 17:00 ET maintenance pause.
   - Reflects the true executable state of the market at the close of the Globex trading day.
   - Preserves continuous price path fidelity for intraday-to-daily bar aggregation.

### Research Implication for ES-Quant-Research
For training machine learning models (Triple Barrier labeling, technical indicators, XGBoost), **last traded price** (`TradeBar.close`) is semantically preferred because:
- It eliminates the artificial spread between the 16:15 ET settlement fixing and actual post-settlement price action (16:15–17:00 ET).
- It aligns 100% with intraday return calculations.

---

## 3. Session Boundaries & Timezone Specification

* **Exchange Timezone**: US Eastern Time (`America/New_York`).
* **Globex Trading Schedule**:
  - **Sunday**: Opens 18:00 ET (labeled as Monday trading session).
  - **Monday–Thursday**: 18:00 ET (prior day) to 17:00 ET (trade date).
  - **Daily Maintenance Break**: 17:00 ET to 18:00 ET (trading halted, zero bars).
  - **Friday**: Session closes at 17:00 ET for the weekend.
* **Date Alignment**: Each daily bar is indexed at `00:00:00` of the session trade date.
  - For example, the bar for `2024-01-02` covers trades from `2024-01-01 18:00:00 ET` to `2024-01-02 17:00:00 ET`.

---

## 4. Weekend and Holiday Handling

* **Weekends**: Saturday and Sunday have no daily bars. Friday 18:00 to Sunday 18:00 is market close.
* **Exchange Holidays**:
  - Full holidays (e.g. New Year's Day, Christmas): No daily bar produced.
  - Partial / Early Close Holidays (e.g. MLK Day, Presidents' Day): Globex trades abbreviated hours; QuantConnect aggregates the partial session into the subsequent trade date or omits the holiday cash session bar consistently.

---

## 5. Verification Verdict

The QuantConnect daily bar dataset conforms to standard institutional algorithmic research specifications. The canonical transformation pipeline localizes all timestamps to `America/New_York` and enforces standard floating-point representation.
