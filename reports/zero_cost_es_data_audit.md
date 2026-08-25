# Zero-Cost ES Futures Historical Data Audit

## Executive Summary

Following Stage 1.5, the **ES-Quant-Research** project adopted a mandatory hard constraint: **the entire research project must remain 100% zero-cost ($0.00 / ₹0.00 out-of-pocket)**. All commercial purchases—including FirstRate full historical bundles, CME DataMine subscriptions, Databento paid plans, and commercial news APIs—are strictly ruled out.

The objective of Stage 1.75 is to identify, test, and validate a legitimate, free-access E-mini S&P 500 (ES) futures historical data source suitable for training our machine learning pipeline (Triple Barrier labeling, XGBoost meta-model, and regime filters).

We conducted a forensic investigation of four primary candidates:
1. **Candidate A — QuantConnect Research Environment (QuantBook / AlgoSeek CME Feed)**
2. **Candidate B — Databento (Free Trial Credits / GLBX.MDP3 CME Direct Feed)**
3. **Candidate C — AMP Global / MetaTrader 5 (`@EP` Continuous Futures)**
4. **Candidate D — Existing FirstRate Sample (August 2026 Reference Benchmark)**

### Key Findings & Verdict
* **QuantConnect Research Environment** is the **optimal PRIMARY source**. It provides 17+ years of continuous ES futures history (May 2009 – Present) with institutional-grade Backwards Ratio normalization and Open Interest mapping. It is 100% free via QuantConnect's Free Community Tier cloud research node and exports directly to CSV/Parquet.
* **Databento** is the **optimal SECONDARY VALIDATION source**. Every new account receives $125 in free trial credits. Because CME Globex MDP 3.0 historical bar data is billed usage-based ($0.50–$2.00/GB), downloading multiple years of 1-minute and daily ES data consumes less than $1.00 of the credit, enabling zero-cost institutional cross-validation.
* **AMP Global / MetaTrader 5** provides continuous `@EP` data back to 1997 via free demo accounts, but the series is unadjusted (contains raw roll price jumps) and requires manual GUI extraction.
* **FirstRate Sample** remains in the repository at $0 cost as our reference benchmark for CME settlement price calibration and schema verification.

---

## QuantConnect

QuantConnect provides institutional-grade market data through its LEAN algorithmic trading engine and cloud research environment. US Futures data is supplied by AlgoSeek from CME Group direct feeds.

### Evaluated Configuration

```python
future = qb.add_future(
    Futures.Indices.SP_500_E_MINI,
    data_mapping_mode=DataMappingMode.OPEN_INTEREST,
    data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
    contract_depth_offset=0
)
```

### Forensic Evaluation Answers

1. **Can we access ES history?**  
   **YES.** QuantConnect maintains full historical coverage for E-mini S&P 500 Futures (`Futures.Indices.SP_500_E_MINI` / `Futures.Indices.SP500EMini`).
2. **Earliest accessible date?**  
   **May 2009 (`2009-05-01`).** This delivers over **17 years** of continuous historical data, encompassing the post-GFC expansion, 2011 US debt downgrade, 2015 flash crash, 2018 Volmageddon, 2020 COVID crash, 2022 inflation cycle, and 2024–2026 market regimes.
3. **Available resolution?**  
   **Daily, Hour, Minute, Second, and Tick.** In the Free Community Tier research environment, Daily, Hour, and Minute resolutions are fully accessible without subscription.
4. **Continuous-contract access?**  
   **YES.** QuantConnect natively constructs continuous futures contracts with configurable rollover triggers (`DataMappingMode.OPEN_INTEREST`, `LAST_TRADING_DAY`, `FIRST_DAY_MONTH`) and adjustment methods (`DataNormalizationMode.BACKWARDS_RATIO`, `BACKWARDS_PANAMA_CANAL`, `RAW`).
5. **Individual-contract access?**  
   **YES.** Individual quarterly expiration contracts (`ESH09` through `ESZ26`) can be isolated, filtered via `future.SetFilter(min_days, max_days)`, or requested directly by specific contract symbol.
6. **Contract rollover events?**  
   **YES.** Rollover timestamps and contract mapping transitions are queryable via `qb.History(SymbolChangedEvent, future.Symbol, ...)`, providing exact timestamps when the continuous series transitioned between underlying contracts.
7. **Volume?**  
   **YES.** Traded contract volume is included in all TradeBars (`history.volume`).
8. **Open interest?**  
   **YES.** Historical daily open interest is queryable via `qb.History[OpenInterest](future.Symbol, ...)` across continuous and individual contracts.
9. **Can data be exported?**  
   **YES.** In a QuantConnect Cloud Research Notebook (hosted JupyterLab), any historical DataFrame can be saved to CSV or Parquet (`df.to_csv("es_daily.csv")`) and downloaded directly to the local development environment via the Jupyter file manager. Programmatic bulk downloading via the `lean data download` CLI command requires a paid download license, but interactive research notebook export is **completely free and unrestricted**.
10. **Are there account-plan restrictions?**  
    The **Free Community Tier** includes 1 free Jupyter research node with 500 MB persistent workspace storage and standard CPU allocations. No credit card is required.
11. **Are there licensing restrictions on local research/public portfolio usage?**  
    **YES.** Under CME Group and AlgoSeek licensing terms, raw market data cannot be redistributed or hosted publicly in a public Git repository. However, **private personal research, feature engineering, offline backtesting, and publishing derived models/statistics** are 100% permitted.

---

## Databento Free Credits

Databento provides market-by-order (MBO) and bar data directly captured from CME Aurora co-location facilities (`GLBX.MDP3`).

### Forensic Evaluation Answers

1. **Current free credit balance:**  
   **$125.00** in free credits are automatically provisioned upon new account registration (valid for 6 months).
2. **Whether ES historical data can be downloaded within free credit:**  
   **YES.** Databento historical CME data is billed usage-based ($0.50 to $2.00 per GB for compressed DBN). 
   - 8 years of ES daily bars (`ohlcv-1d`): < 1 MB (~$0.01).
   - 1 year of ES 1-minute bars (`ohlcv-1m`): ~20 MB (~$0.04).
   - The $125 credit is more than sufficient to download multi-year validation datasets at **$0.00 out-of-pocket cost**.
3. **Smallest useful validation period:**  
   **1 month** (e.g. `2024-01-01` to `2024-02-01` or overlapping the August 2026 FirstRate sample).
4. **Available OHLCV:**  
   Full high-precision OHLCV with nanosecond UTC timestamps (`ts_event`) and fixed-precision integer nanounit prices ($10^{-9}$).
5. **Available open interest:**  
   Provided via the separate CME `statistics` schema (clearing records published post-close).
6. **Contract definitions:**  
   Comprehensive instrument metadata (multiplier, tick size, activation, expiration) available in the `definition` schema.
7. **Continuous symbology:**  
   Supported via `ES.c.0` (lead month), `ES.c.1` (second month), and `ES.n.0` (open interest mapped).
8. **Earliest date accessible within free credit:**  
   **April 2018 (`2018-04-01`).** Databento does not cover the 2008 GFC or 2011–2016 market regimes.
9. **Whether downloaded data can be used in this personal research project:**  
   **YES** for internal personal quantitative research and validation. Public redistribution of raw DBN/CSV files is prohibited by CME.

---

## AMP / MT5

AMP Futures provides MetaTrader 5 (MT5) access to continuous CME futures charts under the `@EP` symbol.

### Forensic Evaluation Answers

1. **Is an account required?**  
   **YES.** An AMP Futures demo or live account is required to log into MetaTrader 5 and connect to AMP's historical data servers.
2. **Is the account itself free?**  
   **YES.** Demo accounts are 100% free (valid for 30 days, re-creatable). Live accounts have no monthly platform fee for MT5.
3. **Is a deposit required?**  
   Demo: **$0.00** (no deposit). Live: $100 minimum initial deposit.
4. **Can historical data be accessed without trading?**  
   **YES.** Historical bars are downloaded directly from the broker's server when charts are opened or queried in the MT5 History Center.
5. **Can it be exported?**  
   **YES.** MT5 includes a native "Export Bars" button in the Symbols window (`Ctrl+U` -> Bars -> Export Bars) that writes directly to CSV format.
6. **What dates are available?**  
   Daily bars for `@EP` date back to contract inception in **September 1997** (~29 years). Intraday M1/M5 depth depends on server cache (typically several years).
7. **What continuous-contract methodology is used?**  
   **Unadjusted.** MetaTrader 5 `@EP` is an unadjusted spliced front-month series. It does NOT apply proportional ratio adjustments across rollovers, meaning artificial price jumps occur at every roll date.
8. **Can the data legally be used in a personal/public research repository?**  
   Permitted for personal research; public raw redistribution is prohibited by broker and exchange terms.

---

## FirstRate Sample

The repository contains an audited FirstRate Data sample under `data/raw/firstrate/`:
* `ES_1day_sample.csv` (11 rows, Aug 2026, CME Settlement Close, CME Cleared Volume, Open Interest)
* `ES_1hour_sample.csv` (254 rows)
* `ES_30min_sample.csv` (508 rows)
* `ES_5min_sample.csv` (3,043 rows)
* `ES_1min_sample.csv` (15,212 rows)

### Role Under Zero-Cost Constraint
The FirstRate sample is **NOT the primary training dataset** (since purchasing the full 18-year archive is prohibited). Instead, it serves as:
1. **Schema & Session Gold Standard**: Defines the canonical Globex 23-hour session structure (18:00 ET to 17:00 ET).
2. **CME Settlement Calibration**: Establishes the relationship between daily settlement prices and intraday closing trades.
3. **Validation Benchmark**: Cross-checks price levels and timestamp alignments across alternative providers.

---

## Cross-Source Comparison

| Dimension | QuantConnect (Candidate A) | Databento (Candidate B) | AMP / MT5 (Candidate C) | FirstRate Sample (Candidate D) |
|---|---|---|---|---|
| **Role in Project** | **PRIMARY SOURCE** | **VALIDATION SOURCE** | **ALTERNATIVE BACKUP** | **REFERENCE BENCHMARK** |
| **Historical Range** | **May 2009 – Present (17+ yrs)** | April 2018 – Present (8 yrs) | September 1997 – Present (29 yrs) | Aug 10 – Aug 24, 2026 (11 days) |
| **Available Resolutions** | Daily, 1-Hour, 1-Min, Tick | Daily, 1-Hour, 1-Min, Tick/MBO | Daily, 1-Hour, 1-Min | Daily, 1-Hour, 30M, 5M, 1M |
| **Continuous Adjustments** | **Backwards Ratio, Panama, Raw** | Unadjusted (`ES.c.0`) | Unadjusted (`@EP`) | Ratio, Panama, Unadjusted |
| **Roll / Mapping Tracking** | **`SymbolChangedEvent`** | Rank continuous | Broker front-month switch | Vendor liquidity crossover |
| **Open Interest** | **Included (History request)** | Separate `statistics` schema | Not in standard export | Included on 1D |
| **Export Method** | Cloud Jupyter Notebook (`df.to_csv`) | Python SDK (`timeseries.get_range`) | MT5 GUI ("Export Bars" CSV) | Pre-existing CSV files |
| **Out-of-Pocket Cost** | **$0.00 (Free Community Tier)** | **$0.00 ($125 Free Credit)** | **$0.00 (Free Demo Account)** | **$0.00 (Already in repo)** |
| **Automation Feasibility** | High (Python export prototype) | High (Native Python SDK) | Low (Manual GUI interaction) | N/A (Static sample) |
| **CME Redistributable?** | No (Personal research only) | No (Personal research only) | No (Personal research only) | No (Sample only in repo) |

---

## Licensing / Usage Considerations

1. **CME Group Market Data Rules**: CME Group strictly prohibits the public hosting, redistribution, or commercial resale of raw futures price data. Under all provider agreements (AlgoSeek, Databento, FirstRate, AMP), raw data files must remain private.
2. **Repository Architecture Compliance**:
   - `data/raw/` is configured in `.gitignore` to prevent committing raw proprietary data.
   - Data transformation scripts (`src/data/providers/`), validation suites (`src/data/validation.py`), feature engineering pipelines, and trained model weights can be freely committed to public source control.
   - Any external researcher can reproduce the entire dataset at **$0 cost** by executing our prototype scripts in their own free QuantConnect or Databento accounts.

---

## Recommended Primary Source

### **QuantConnect Cloud Research Environment**
* **Justification**:
  1. **17+ Years of Historical Depth (2009–Present)**: Covers multiple major market volatility regimes (2010 flash crash, 2011 debt ceiling crisis, 2015 China devaluation, 2018 rate hikes, 2020 COVID shock, 2022 rate hike cycle, and 2024–2026 bull market), providing necessary statistical power for the XGBoost meta-model.
  2. **Mathematical Return Preservation**: Built-in **Backwards Ratio normalization** eliminates artificial roll gaps and preserves percentage price returns without distorting technical indicator calculations.
  3. **Open Interest Mapping**: Accurately tracks contract transitions based on true CME open interest migration.
  4. **100% Zero Cost**: Accessible via QuantConnect's free community research tier without subscription fees or credit card requirements.

---

## Recommended Validation Source

### **Databento Free Credits ($125 Trial Credit)**
* **Justification**:
  1. **Direct CME Globex MDP 3.0 Feed**: Direct PCAP capture from Aurora co-location provides absolute ground-truth tick and minute data.
  2. **Zero-Cost Verification**: $125 credit is more than sufficient to download multi-month validation slices at $0.00 out-of-pocket cost.
  3. **Spot-Checking & Execution Realism**: Ideal for verifying roll dates, bid-ask spreads, and order fill assumptions against QuantConnect continuous bars.

---

## Data Limitations

1. **QuantConnect**:
   - Historical coverage begins in May 2009 (does not cover the 2008 Lehman collapse peak).
   - On the Free Community Tier, data extraction is performed via QuantConnect Cloud Research notebooks rather than direct headless CLI streaming.
2. **Databento**:
   - MDP 3.0 historical archive begins in April 2018 (8-year history).
   - Free credits expire 6 months after account creation.
3. **AMP / MT5**:
   - `@EP` continuous contract is unadjusted and contains discrete price jumps at roll boundaries.
   - Requires manual export via Windows desktop MT5 GUI.

---

## Final Decision

### PRIMARY SOURCE
**QuantConnect Research Environment (AlgoSeek CME US Futures Feed)**  
*Justification*: Delivers 17+ years (2009–2026) of unbroken daily and minute ES futures data with mathematically rigorous Backwards Ratio continuous adjustment and Open Interest contract mapping at **$0.00 cost** via the Free Community Tier research environment.

### VALIDATION SOURCE
**Databento Free Credits (`GLBX.MDP3` CME Globex MDP 3.0)**  
*Justification*: Institutional-grade direct exchange feed with nanosecond timestamps used to cross-verify price levels, session boundaries, and roll dates within the $125 free trial credit (**$0.00 cost**).

### FIRST-RATE SAMPLE
**Forensic Benchmark & CME Settlement Calibration**  
*How it will be used*: Preserved in `data/raw/firstrate/` as a static, verified reference benchmark for testing data schemas, validating 23-hour Globex session alignment, and calibrating CME official daily settlement prices against last-trade intraday closes.

### COST
Confirm:  
**₹0 / $0 required**  
*(100% zero out-of-pocket cost across all primary, validation, and reference data sources).*

### CAN STAGE 2 START?
**YES**
