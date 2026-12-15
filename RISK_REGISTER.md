# RISK_REGISTER.md

| ID | Risk | Likelihood | Impact | Severity | Mitigation | Status |
|---|---|---|---|---|---|---|
| R-01 | Synthetic data mistaken for real market evidence (by users, reviewers or recruiters) | Certain (was occurring) | Severe: reputational and scientific | **Critical** | Provenance fields everywhere, site banner, corrected README and artifacts, `provenance` stored on every experiment and shown on every result | Mitigated this pass |
| R-02 | Committed real QuantConnect prototype parquet (41 rows) may breach vendor redistribution terms | Medium | Medium (licence) | **High** | Flagged for owner. Do not add more vendor data to git. Owner decides whether to purge from history | Open (owner decision) |
| R-03 | Metric bugs (drawdown, Sortino, sentinels) mislead comparisons | Certain (confirmed) | High | **High** | New `performance.py` with reference tests. Legacy functions fixed | Mitigated |
| R-04 | Overlapping-trade compounding inflates returns and understates risk | Certain | High | **High** | Single-position portfolio backtester with daily MTM | Mitigated |
| R-05 | Selection bias: Dev reused for selection and then reported as OOS | Certain | High | **High** | Walk-forward evaluation in the workspace. Docs call out C-3. A future real-data protocol must pre-register partitions | Partially mitigated |
| R-06 | No real data available locally beyond small samples | Certain | High (blocks real conclusions) | **High** | Importer plus registry ready. Owner to license data | Blocked on owner |
| R-07 | API exposed publicly without auth | Medium | Medium | Medium | Optional bearer token for mutating endpoints, CORS allow-list, rate limit, body-size limits. Single-user design documented | Mitigated (single-user) |
| R-08 | Gap risk understated by barrier fills | Medium on real data | Medium | Medium | Gap-aware fills in the new engine | Mitigated |
| R-09 | Small samples (N=2 holdout) presented with CIs | Certain | Medium | Medium | Minimum-N guards. Metrics return `None` + reason below thresholds | Mitigated |
| R-10 | SQLite file lost on ephemeral hosts | Medium | Medium | Medium | Persistent volume required (DEPLOYMENT.md). Postgres path documented | Documented |
| R-11 | Dependency drift (pinned future versions, e.g. pandas 3) | Low | Low | Low | requirements pinned. CI runs the tests | Mitigated |
| R-12 | Long computations block the API (intraday, parameter sweeps) | Low today | Medium | Low | Daily runs <1 s. A sweep cap is enforced. Worker queue planned | Accepted |
