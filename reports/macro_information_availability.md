# ES-Quant-Research — Macroeconomic Information Availability Protocol

## 1. Decision & Execution Timing

All macroeconomic features operate under the strict **End-of-Day Decision Point**:
* **Decision Timestamp**: $\text{Close}[t]$ (17:00 ET).
* **Trade Fill Timestamp**: $\text{Open}[t+1]$ (Next session open).

---

## 2. Macro Feature Availability Registry

| Feature Name | Economic Observation Date | Release Date / Time | Vintage Date | Available At | Safe For Close[t]? |
|---|---|---|---|---|---|
| `t10y2y` | Day $t$ | Day $t$ (16:30 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `t10y2y_change_5d` | Day $t$ vs $t-5$ | Day $t$ (16:30 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `t10y2y_change_20d`| Day $t$ vs $t-20$| Day $t$ (16:30 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `dff` | Day $t-1$ | Day $t$ (09:00 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES (1-Day Lag Enforced)** |
| `dff_change_5d` | Day $t-1$ vs $t-6$ | Day $t$ (09:00 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `dff_change_20d`| Day $t-1$ vs $t-21$| Day $t$ (09:00 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `vix` | Day $t$ | Day $t$ (16:15 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `vix_change_5d` | Day $t$ vs $t-5$ | Day $t$ (16:15 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `vix_change_20d`| Day $t$ vs $t-20$| Day $t$ (16:15 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `vix_percentile`| Trailing 252 sessions | Day $t$ (16:15 ET) | Day $t$ | Close$[t]$ (17:00 ET) | **YES** |
| `dff_unlagged_t`| Day $t$ | Day $t+1$ (09:00 ET) | Day $t+1$ | Day $t+1$ (09:00 ET) | **FORBIDDEN (Leakage)** |
