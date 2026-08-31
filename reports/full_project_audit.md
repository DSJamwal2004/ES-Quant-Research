# ES-Quant-Research — Full Project Audit (Pass 1)

**Auditor**: Claude (Sonnet 5), working session dated 2026-08-28
**Method**: Direct inspection of the extracted repository (349 files) plus live execution — `pytest`, `npm run typecheck`, `npm run lint`, `npm run build`, and manual cross-referencing of JSON artifacts against `README.md`, `design-preview.html`, and each other. Nothing in this report is inferred from the README or prior reports without independent verification against source.

---

## 0. Integrity & Safety Statement (read first)

- **Final holdout: not reopened, not rerun, not retrained, not modified.** Before any other action, SHA-256 baselines were recorded for the three locations the holdout results and access-audit files live in:

  | File | SHA-256 |
  |---|---|
  | `experiments/stage5/final_holdout_results.json` (canonical) | `800be84b8000fa3798176d06c516331cb92c61792eaa7d1833fd19d101adcf3a` |
  | `experiments/stage5/final_holdout_access.json` (canonical) | `cf7b7db1d08812f31e1d0f73947954d719f988a1841eefb96539c2452c5fa440` |

  Identical hashes were confirmed for the copies in `artifacts/` and `app/api/data/`, proving the publish pipeline (`scripts/build_app_artifacts.py`) propagates a single canonical source without drift. Hashes were re-verified **after** the P0 edits below and are byte-for-byte identical to the baseline.
- The `results_sha256` field embedded in `final_holdout_access.json` (`540ce75a84eef7ae938da89e171dea245f37b707ec526c2370a6dd03dba1ed29`) matches the truncated hash rendered in `design-preview.html`'s footer, confirming the visual mockup was built against real pipeline output, not placeholder text.
- **Zero research code was touched.** Nothing under `src/`, `scripts/`, `experiments/`, `data/`, or `configs/` was modified. The only edits made in this pass are listed in §5 (two dependency/packaging fixes and one documentation table) and are non-research, non-numerical.

---

## 1. What This Repository Actually Is

The zip is named `ES-Quant-Research-frontend-phaseAB.zip`, which reads as "frontend only." **It is not.** It is the full monorepo:

| Directory | Files | Contents |
|---|---:|---|
| `src/` | 35 | Python package: data providers, features, strategy, labeling, models, risk, evaluation, inference, validation |
| `scripts/` | 20 | Pipeline orchestrators for Stages 3A–3D, 4A–4D, 5, plus dataset/artifact builders |
| `tests/` | 31 | 174 pytest cases (unit, golden-regression, integration) |
| `experiments/` | 49 | Stage-by-stage JSON results, Stage 3 prediction parquets |
| `data/processed/` | 15 | Real parquet datasets: canonical OHLCV, features, labels, meta-labels, macro/news features |
| `reports/` | 42 | Markdown research write-ups (one per stage, plus data-provenance audits) |
| `configs/` | 6 | YAML protocol/feature configs |
| `notebooks/` | 3 | Audit notebooks |
| `app/`, `components/`, `lib/` | 35 + 18 + 4 | Next.js 16 / React 19 application |
| `artifacts/` | 12 | Published JSON artifacts (identical copies of `app/api/data/*`) |

349 files, ~4.9 MB uncompressed. This is a real, populated research codebase, not a scaffold.

**This is also clearly not a first pass.** Two pieces of internal evidence show it's a continuation of prior iterative work against a version of this same brief:

- `lib/sections.ts` contains the comment: *"Mirrors the brief's own canonical 'A-J' page structure (section 43) — 10 stops."* — a direct reference to a numbered section of an earlier version of the instructions I was given.
- `reports/productization_status.md` is explicitly addressed to *"the Frontend/UI Agent"* as a distinct downstream collaborator, and documents a prior consolidation pass (fixing `requirements.txt` encoding, adding `xgboost`/`databento` to `pyproject.toml`, isolating heavy parquet data from the web bundle).

Practical implication: I have treated this as **continuing** disciplined prior work, not restarting it. The data-layer and API design in particular (§4) are already well-built and should be extended, not replaced.

---

## 2. Verified Facts

Claims below were checked directly, not taken on trust.

### 2.1 Numbers are internally consistent
Final holdout figures (415 sessions, 7→2 trades, 50.00% win rate, PF 0.782/0.779, −0.25%/−0.26% return, 0% MaxDD, Category B) match exactly across `README.md`, `design-preview.html`, `experiments/stage5/final_holdout_results.json`, and both downstream copies.

### 2.2 The 13 Tier-A features are exactly what's documented
`src/features/tier_a.py::TIER_A_FEATURE_NAMES` contains exactly 13 named features, matching `configs/ml_features.yaml`'s `tier_a_core` list one-for-one.

### 2.3 Test suite: 171/174 pass here; the gap is fully explained, not a regression
Running `pytest` in this sandbox gives **171 passed, 3 failed** (all in `TestProviderInterfaces`, `tests/test_validation.py`). Root cause, confirmed by reading the source: all three failures require `data/raw/firstrate/` or `data/raw/quantconnect_validation/`, which `.gitignore` correctly excludes (*"RAW & PRIVATE DATA (never commit commercial datasets)"*). The third failure (`status == "prototype"` vs. expected `"verified_validation_prototype"`) is the same root cause — `src/data/providers/quantconnect.py::metadata()` returns the "verified" status only when the raw file is actually found and validated. This matches `reports/productization_status.md`'s own claim of "174 passed, 0 failures" from the original environment (`C:/Projects/ES-Quant-Research`, where the gitignored data was present locally). **Not a regression — an expected gap from a clean clone.**

### 2.4 Frontend build is genuinely healthy
`npm install` (413 packages, clean), `npm run typecheck` (0 errors), `npm run lint` (0 errors), `npm run build` (succeeds, Turbopack, 16.0s) all pass without modification. `/` prerenders fully static; all 12 API routes compile as serverless functions. No secrets required.

### 2.5 The current frontend matches the brief's own self-assessment — verified, not assumed
Inspected `app/page.tsx` (one linear import of 13 sections, no routing) and `components/sections/MetaLabeling.tsx` as a representative section: GSAP `useGSAP`/`ScrollTrigger` stagger-fade on scroll, correct typed reads from `lib/data.ts`, **zero interactive state** — no click, drag, slider, or drill-down anywhere in the component. This is real, well-executed "scroll → reveal → read," exactly as described. It is not yet a lab.

### 2.6 Data-layer discipline is already good
`lib/data.ts` re-exports typed JSON with an explicit comment that it "transforms, recomputes, or derives" nothing, and includes a thoughtful `isStatisticallyDegenerate()` guard against showing million-percent profit-factor artifacts at N=1. No hardcoded research numbers found in the files inspected.

### 2.7 The Stage 4B "discrepancy" — diagnosed precisely
The brief flagged that `research_history.json` might misattribute a validation return figure. Here is what's actually happening, confirmed against three independent files:

| Source | RF validation return (Base) | Context |
|---|---|---|
| `experiments/stage4b/validation_evaluation.json` (`E4B-2_Random_Forest`) | **+2.68%** | Interim Stage 4B model comparison, **before** volatility-targeted position sizing existed |
| `reports/stage4b_meta_label_results.md` | **+2.68%** | Same interim figure, same 15 trades, 66.67% win rate |
| `artifacts/validation_results.json` (served live at `/api/validation`) | **+4.96%** (Base) / **+4.92%** (Cons.) | Same 15 trades, same 66.67% win rate, **after** Stage 4C's frozen volatility-parity sizing was applied |

Both numbers are real and both are for the same 15 trades — they differ because Stage 4C changed *how many contracts* those trades were sized at, not which trades were taken. `research_history.json`'s Stage 4B milestone entry (*"...converting negative baseline (−0.88%) into positive return (+2.68%)"*) is an accurate record of what Stage 4B itself found, but a reader comparing that sentence to the live Validation section (+4.96%) could reasonably think the two contradict each other, since nothing currently marks +2.68% as the *pre-sizing* number.

**Correction is not "the number is wrong" — it needs a citation, not a rewrite.** The right fix is Category A (safe productization): add a short inline annotation in the frontend wherever this milestone renders (e.g. "pre-sizing comparison — see Validation for the frozen system's final figure"), or a `note` field alongside the existing text. `research_history.json`'s prose should **not** be silently rewritten; it is a correct historical record of Stage 4B, not a bug. **Not yet implemented** — flagged here for the next pass once `ResearchEvolution.tsx` (the consumer of this file) has been read in full.

---

## 3. Architecture Assessment

### 3.1 Research pipeline
`data → features (tier_a/technical/volatility/returns/signals/macro/news) → strategy (donchian) → labeling (triple_barrier) → models (frozen_model/baselines) → inference → risk (sizing) → backtesting → evaluation (metrics) → validation (purged_cv)`. Module boundaries are clean and single-purpose. I have **not yet** done a line-by-line re-derivation of leakage safety, exact Triple-Barrier semantics, or the volatility-parity sizing formula — that is real remaining work, not something I'm treating as pre-verified (see §6).

### 3.2 Data flow / API architecture
Single source of truth confirmed by hash: `experiments/stage5/*` → `scripts/build_app_artifacts.py` → `artifacts/*` → `app/api/data/*` → `app/api/*/route.ts` → `lib/data.ts` → components. 12 live routes; `README.md` previously documented only 9 (fixed in §5).

### 3.3 Frontend architecture
Single page (`app/page.tsx`), 13 sections, no routing, GSAP-driven scroll motion throughout, Tailwind 4 + custom design tokens matching `design-preview.html`'s Fraunces/Archivo/JetBrains Mono system. Reusable primitives exist (`InstrumentPanel`, `MetricStat`, `Container`, `Reveal`) but there is no interactive-state layer yet (no lab pattern, no client-side exploration components).

### 3.4 Deployment architecture
Already Vercel-clean by the evidence in §2.4: static-first, serverless API routes, no Python runtime needed at request time, no secrets needed for the frozen research. **Recommendation: keep Option A (Next.js + Vercel), reinforced rather than replaced.** I see no evidence in this pass that justifies Option B or C (a separate Python/Streamlit environment) — everything the public app needs is already precomputed into JSON. The one open product decision that *would* push toward a compute backend is whether "Strategy Lab" should support truly arbitrary, live-computed Donchian lookbacks, versus a denser precomputed grid (e.g. every lookback 5–60 instead of the current handful) still served as static JSON. That's a product choice, not an architecture defect — flagged in §7, not decided unilaterally here.

---

## 4. Confirmed Issues Fixed This Pass (Category A — safe, mechanical, zero research impact)

| # | Issue | Evidence | Fix |
|---|---|---|---|
| 1 | `pyproject.toml` declared `build-backend = "setuptools.backends.legacy:build"`, which doesn't exist | `pip install -e .` failed with `ModuleNotFoundError: No module named 'setuptools.backends'` | Changed to `setuptools.build_meta`. Re-ran `pip install -e .` → succeeds. |
| 2 | `xgboost` is in `pyproject.toml` dependencies and imported by `src/models/baselines.py` + 8 scripts + 2 tests, but absent from `requirements.txt` | `grep -i xgboost requirements.txt` → no match. README's own quickstart (`pip install -r requirements.txt`) would not install it. | Added `xgboost==3.4.1` (latest available; not the frozen model — XGBoost only appears in *comparison* baselines, never the production RF, so this has no effect on any frozen number). |
| 3 | `README.md`'s API reference table listed 9 endpoints; 12 are live | Confirmed via `npm run build` route output | Added `/api/model-results`, `/api/holdout-access`, `/api/friction-stress` to the table. |

**Regression check after these three edits**: `pytest` → still 171 passed / 3 failed, identical failure set. `pip install -e .` → now succeeds. Final holdout hashes → byte-identical to the pre-edit baseline in §0. No frontend files were touched, so `npm` checks were not re-run (nothing could have affected them).

---

## 5. What Is *Not* Yet Verified (explicit scope boundary)

To be direct about the limits of this pass, so nothing here is mistaken for more coverage than it is:

- No line-by-line reproduction check of Triple-Barrier labeling, the volatility-parity sizing formula, or purged cross-validation boundaries against their spec in `configs/research_protocol.yaml` / `configs/protocol2.yaml`.
- Only 1 of 13 frontend sections (`MetaLabeling.tsx`) and 1 of 35 `src/` modules were read in full; the rest were sampled or inventoried by name/structure only.
- `tests/test_golden_regression.py` passes, but I have not yet read what values it actually pins.
- No accessibility, responsive-breakpoint, or error/loading-state audit performed yet.
- The Stage 4B annotation fix (§2.7) is diagnosed but not implemented.

---

## 6. Prioritized Roadmap

**P0 — critical correctness (done this pass):** items in §4.

**P0 — critical correctness (proposed, not yet done):** add the Stage 4B provenance annotation (§2.7) once `ResearchEvolution.tsx` is read.

**P1 — flagship interactivity (needs a sequencing decision — see chat):** build 1–2 "Lab" experiences properly rather than a shallow pass across all eight. Strongest candidates, in order of research-story importance: **Meta-Labeling Lab** (probability distribution + threshold, using the real per-trade data already in `experiments/stage4a5` and `stage4b`) and **Strategy Lab** (Donchian lookback sensitivity, data already exists in `experiments/stage4a5/donchian_lookback_sensitivity.json`).

**P2 — broaden interactivity:** Feature Explorer (mini visualizations per feature), Risk Simulator, Stress Lab, Leakage Timeline, Trade Replay — once the P1 pattern is established and reusable.

**P3 — Protocol 3.0 (future research only, never silently merged into Protocol 2.0):** the README's own listed candidates — higher-frequency intraday bars, cross-asset (NQ/RTY) confirmation, order-flow-based sizing.

---

## 7. Explicit Non-Actions

- Final holdout: not reopened, not rerun, not retrained, not used for any development decision.
- No feature, label, model, or strategy code modified.
- No new data acquired or fabricated.
- No research conclusion rewritten; the one identified ambiguity (§2.7) is slated for annotation, not rewriting.
