# Meta-Labeling Lab & Strategy Lab — Implementation Report

Scope: (1) Stage 4B provenance annotation, (2) Meta-Labeling Lab (flagship), (3) Strategy Lab, built in that order per direction. This report covers UX, data used, interactions, tests, and P2-readiness of the reusable pattern.

---

## 1. Stage 4B provenance annotation

**What changed**: `scripts/build_app_artifacts.py`'s Stage 4B entry gained one new field, `provenance_note`. The original `milestone` text is byte-for-byte unchanged.

```
"provenance_note": "The +2.68% above is this stage's own interim figure, measured
before Stage 4C's volatility-targeted position sizing existed. Once sizing was
frozen, the same 15 selected trades / 66.7% win rate carried a Validation return
of +4.96% (Base) / +4.92% (Conservative) — see the Validation section for the
authoritative, final figure."
```

`ResearchEvolution.tsx` renders it as a distinct amber-accented line beneath the milestone (not inline with it, not the same color as historical text), so it reads as *added context*, not an edit to the record. `lib/types.ts`'s `ResearchHistoryData` gained the field as optional so every other stage entry is untouched.

**No reinterpretation occurred.** Both figures (+2.68% and +4.96%/+4.92%) are exactly what they always were, in their original files. Nothing was recomputed or re-judged — the annotation only tells the reader which one is which.

---

## 2. Data used — and one thing deliberately *not* shipped

Neither Lab uses invented data. Both are built on `experiments/productization/candidate_explorer.json`, produced by the new `scripts/build_candidate_explorer_data.py`.

**How it works**: reuses the frozen `donchian.py` signal formula, the frozen `generate_meta_labels()` (PT=2.0σ / SL=2.0σ / horizon=10, unchanged), and the frozen RF spec (100 trees, depth 3, min-leaf 5, `random_state=42`) fit on TRAIN only — then scores Development, Validation, and Final Holdout candidates read-only. This is re-derivation for **display**, not new research: no hyperparameter, feature, or threshold choice was made anywhere in it.

**Safety gate, and what it caught**: before writing anything, the script asserts its own recomputed aggregates against the already-published artifacts.

| Partition | Recomputed | Official | Result |
|---|---|---|---|
| Candidate counts (Train/Dev/Val/Holdout) | 116 / 67 / 26 / 7 | 116 / 67 / 26 / 7 | Exact match |
| Development, unfiltered win rate | 61.19% | 61.19% (`reports/stage4b_meta_label_results.md`) | Exact match |
| Final Holdout, selected trades & win rate | 2 trades, 50.00% | 2 trades, 50.00% (`experiments/stage5/final_holdout_results.json`) | Exact match |
| **Validation**, unfiltered win rate | 38.46% | 50.00% (`experiments/stage4b/validation_evaluation.json`) | **Mismatch** |
| **Validation**, RF-selected win rate | 46.67% | 66.67% (`artifacts/validation_results.json`) | **Mismatch** |

The Validation mismatch is real and unresolved: candidate counts and selected-trade counts match exactly, but which specific days end up as wins differs enough to move the win rate. The `barrier_hit` composition shows 5 "vertical" (timeout) events in Validation and *zero* in Development, which is the visible fingerprint of the discrepancy. Likely explanation: the 2023–2024 window of this exported canonical parquet has drifted slightly from whatever snapshot originally produced the Stage 4B/4C numbers (e.g. a vendor bar revision) — Development (further from any re-export) and Holdout (evaluated in the same pass as this parquet) both reproduce exactly, which is consistent with that explanation but doesn't prove it.

**Decision**: the script hard-asserts on Development and Holdout only and refuses to write anything if either fails. Validation candidates are computed internally for diagnostic purposes but are excluded from the published file (`partitions_excluded` documents why, in the JSON itself). The site's actual Validation numbers, everywhere they already appeared, are completely unaffected — this only concerns a *new* per-candidate view that was never going to be built for Validation until this is reconciled.

**Result published**: 74 real candidates (67 Development + 7 Final Holdout), each with its full 13-feature snapshot, the frozen model's probability, the threshold decision, and the real Triple-Barrier outcome — wired through the existing artifact pattern (`artifacts/candidates.json` + `app/api/data/candidates.json` + `GET /api/candidates` + `lib/data.ts::getCandidateExplorer()`), identically to every other artifact on the site.

---

## 3. Meta-Labeling Lab — UX & interactions

Kept the existing pipeline-diagram header (it was already good orientation) and added a genuinely stateful lab beneath it:

- **Partition toggle** (Development / Final Holdout) and **decision filter** (All / Taken / Rejected) — plain toggle buttons, `aria-pressed`, no new dependency.
- **Candidate list** — every candidate in the current filter, a dot colored by decision (sage = taken), letter badge for side. Click to select.
- **Detail panel**, causally ordered top to bottom exactly as the site's own pipeline diagram describes it:
  1. Entry / profit-barrier / stop-barrier (what the trade would have looked like)
  2. **Feature snapshot** — new `FeatureBars` primitive: all 13 Tier-A features as marker positions within the *real* observed range across all 74 candidates (computed client-side from the actual payload, not invented scale)
  3. **Probability meter** — new `ProbabilityMeter` primitive: a fixed track from 0–1 with the frozen τ=0.50 drawn as a static tick (not draggable — there is no control that could be mistaken for "moving the threshold")
  4. Decision badge (Taken/Rejected) → outcome badge (Won/Lost, barrier type, return, horizon)
- For rejected candidates, the real outcome is still shown, with a line explaining why: the Triple-Barrier label exists regardless of the model's decision, so a rejected candidate's real result is checkable against the model's judgment. This came directly from having real per-candidate data rather than aggregates.
- Motion: the existing pipeline-diagram stagger reveal is unchanged; the detail panel now also does a short opacity/position resettle on every selection change (`useGSAP` keyed on the selected candidate's id) so a click reads as "new evidence just arrived," not a static content swap. Respects `prefers-reduced-motion` via the existing `prefersReducedMotion()` check.

## 4. Strategy Lab — UX & interactions

- **Lookback table is now clickable** (was a static list). Selecting a row shows a callout underneath: for the frozen 20d row, a straightforward statement that everything downstream is built on it; for any other lookback, an explicit **counterfactual label** — "this was never taken further, no model or holdout was built on it" — so exploring 15d/25d/30d cannot be mistaken for an alternate frozen system.
- **Real signal timeline**: all 74 published candidates plotted on an actual 2020–2026 time axis by `signal_date`, filled = taken, hollow = rejected, cyan = long, amber = short. The 2023–2024 gap (Validation, intentionally not plotted) is labeled in place rather than left as an unexplained empty stretch. Clicking a point shows a one-line caption with a jump-link into the Meta-Labeling Lab for the deeper view — the two Labs are cross-linked, not siloed.

---

## 5. Tests run

| Check | Result |
|---|---|
| `python3 -m pytest -q` | 171 passed, 3 failed — **same 3 as before this work**, same root cause (gitignored local vendor data), unrelated to any change made here |
| `npm run typecheck` | Clean, before and after |
| `npm run lint` | Clean, before and after |
| `npm run build` | Clean, `/` still static, 13 API routes now (added `/api/candidates`) |
| Final holdout SHA-256 (`experiments/stage5/final_holdout_results.json`, `final_holdout_access.json`, and both downstream copies) | **Byte-identical to the baseline recorded before any edit in this entire session** — checked after the P0 fixes, after the artifact rebuild, and again just now after both Labs |

No visual/screenshot QA was performed — this environment has no browser tool available. Everything above is static analysis plus a successful production build; an actual visual pass (spacing, mobile breakpoints, contrast) is still worth doing before treating this as final.

---

## 6. Is the reusable pattern ready for P2?

Yes, with two pieces now in place that the remaining Labs (Feature Explorer, Risk Simulator, Stress Lab, Leakage Timeline, Trade Replay) can lean on directly:

- **The artifact pipeline pattern extends cleanly.** Adding `candidates.json` required exactly the same five touch points as every existing artifact (derivation script → `build_app_artifacts.py` entry → `lib/types.ts` → `lib/data.ts` → `route.ts`), no new plumbing had to be invented.
- **`ProbabilityMeter` and `FeatureBars` are genuinely reusable**, not one-off: a Risk Simulator could reuse a meter-style primitive for volatility-vs-target; a Feature Explorer could reuse `FeatureBars`' range-relative-marker idea directly.
- **What's *not* yet reusable**: the candidate-list-plus-detail-panel layout is currently hand-built inside `MetaLabeling.tsx` rather than extracted into its own component. If Trade Replay wants the same list/detail shape, it should be pulled out into a shared primitive first rather than copy-pasted a second time.
- **The bigger open question for P2 is data, not UI**: Risk Simulator and Stress Lab interactions depend on artifacts that either don't exist yet in a per-scenario form (`risk_results.json` is aggregate-only) or would need the same kind of careful, safety-gated re-derivation this Lab required for Validation. That reconciliation work — not component-building — is likely the actual bottleneck for P2, and is worth sizing before committing to which Lab comes next.

---

## 7. Explicit integrity confirmation

- Final holdout: not reopened, not rerun, not retrained, not used for any decision. Read-only, once, for display, and only after Development and Holdout both independently proved exact reproduction.
- No feature, label, model, or strategy code was modified — only reused as-is.
- `research_history.json`'s historical text: unchanged. Only an additive, clearly-distinguished note was added.
- Validation candidate-level data: not published, specifically because it could not be verified. This is the one place this pass chose not to publish something it built, rather than publish something unverified.
