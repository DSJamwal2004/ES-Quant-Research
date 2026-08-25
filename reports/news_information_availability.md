# ES-Quant-Research — Financial News Timestamp Normalization & Availability Protocol

## 1. Decision Cutoff Protocol

To guarantee zero look-ahead bias, all financial news articles are mapped to trading sessions using the **17:00 ET End-of-Day Decision Cutoff**:

```text
Article Published (UTC) --> Normalized to America/New_York --> Mapped to Trading Session t / t+1
```

---

## 2. Session Mapping Rules

| Publication Window (Eastern Time) | Decision Session Assignment | Justification |
|---|---|---|
| **Trading Day $t$: 00:00 to 17:00 ET** | **Session $t$** | Headline published before decision cutoff; fully available at Close$[t]$. |
| **Trading Day $t$: 17:01 to 23:59 ET** | **Session $t+1$** | Published after market close; cannot influence decision at $t$. |
| **Friday: 17:01 to 23:59 ET** | **Monday Session ($t_{\text{Mon}}$)** | After-close news over weekend influences Monday's decision. |
| **Saturday / Sunday (All Hours)** | **Monday Session ($t_{\text{Mon}}$)** | Weekend news incorporated into Monday's session. |
| **CME Holiday (All Hours)** | **Next Open Session ($t_{\text{next}}$)**| Holiday headlines mapped to next active trading session. |

---

## 3. Daylight Saving Time (DST) & Timezone Normalization
* All article timestamps are parsed and stored in **UTC (ISO-8601)** format.
* Dynamic timezone conversion via `America/New_York` automatically adjusts for U.S. Eastern Daylight Time (EDT, UTC-4) and Eastern Standard Time (EST, UTC-5), eliminating 1-hour alignment drift.
