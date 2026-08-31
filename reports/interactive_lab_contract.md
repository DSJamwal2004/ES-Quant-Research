# The Interactive Lab Contract

Every "Lab" on this site (Meta-Labeling, Trade Replay, and whatever comes after) is held to the same contract. This document makes that contract explicit — extracted from what Meta-Labeling Lab and Trade Replay actually do, not written in the abstract and hoped for. A Lab that can't satisfy every clause here isn't ready to ship, regardless of how good the UI looks.

---

## 1. Data Integrity Contract

**1.1 — Every number traces to an authoritative artifact.** No interactive control may display a value that was invented, interpolated, or estimated to fill a gap. If the real data needed for an interaction doesn't exist, the interaction doesn't ship — see §1.5.

**1.2 — New derivation is display-only, never new research.** A Lab may re-run frozen, already-tested code (a signal formula, a labeling function, a frozen model spec, a sizing formula) to produce a friendlier *view* of an existing conclusion. It may never introduce a new hyperparameter, feature, threshold, or modeling choice. The test: could this code change what the frozen research concluded? If yes, it's out of bounds.

**1.3 — Reconciliation gate.** Any script that re-derives data for display must assert its own output against the already-published authoritative artifact for the same thing, *before* writing anything:

```
recomputed = <re-run frozen code>
official   = <load already-published artifact>
assert recomputed == official   # exact, or write nothing
```

This isn't a lint check to silence — it's the mechanism that catches real problems. It already has, twice: once for the Meta-Labeling candidate data (Validation's win rate didn't reproduce), and again while scoping Risk Simulator (Validation's *sizing* numbers did reproduce exactly, which is why Risk Simulator is allowed to use the sizing formula at all).

**1.4 — Partial failure means partial publication, not full withholding or full publication.** When Development and Final Holdout both reconcile but Validation doesn't, the answer is "ship Development and Holdout, exclude Validation" — not "ship nothing" (throws away two-thirds of verified, real data) and not "ship all three with a caveat" (a caveat next to a wrong number is still a wrong number on the page). Exclusions are recorded in the artifact itself (a `partitions_excluded` field or equivalent), not only in prose somewhere else.

**1.5 — When in doubt, withhold.** A discrepancy between reconstruction and publication is resolved in favor of *not showing the affected view*, never in favor of showing a best guess. This applies even when a plausible explanation exists (e.g. "probably a vendor data revision") — a plausible explanation is not a proof.

**1.6 — The artifact pipeline has exactly five touch points**, and a new Lab's data should use all five rather than inventing a shortcut:

```
(derivation script, if new display data is needed)
        -> scripts/build_app_artifacts.py   (load + republish)
        -> lib/types.ts                     (typed shape)
        -> lib/data.ts                      (typed accessor)
        -> app/api/<name>/route.ts          (HTTP surface)
```

**1.7 — Frozen artifacts are read-only, always.** No Lab, no interaction, no user input ever writes back to `experiments/stage5/`, `artifacts/`, or any file whose hash is part of the holdout integrity chain. Verified by SHA-256 diff before and after every change, every time.

---

## 2. Interaction Design Contract

**2.1 — One source of selection per Lab.** If two views need "which historical thing am I looking at," they share the selection state rather than each maintaining their own picker. Trade Replay is a tab inside Meta-Labeling Lab's detail panel for exactly this reason — the alternative (a third, separate candidate list) would let a visitor have three different candidates "selected" across the page at once, which contradicts the whole point of a causal, connected narrative.

**2.2 — Frozen vs. counterfactual is always visually distinguishable, never just stated once in prose.** Concretely: a fixed reference (the frozen threshold, the frozen lookback, the frozen capital/target-vol) is drawn as a static marker, never a draggable control that could be mistaken for changing the real system. Anything the user *can* change gets a live badge or label the moment its value diverges from the frozen default, not just a one-time caption above the widget.

**2.3 — User-adjustable inputs are anchored in real data wherever real data exists.** A slider's bounds come from the real observed range in an already-verified artifact (e.g. `FeatureBars`' marker position is relative to the real min/max across all 74 verified candidates), not an arbitrary round number. Free-form override is still allowed where the interaction calls for genuine what-if exploration — but the *default* and the *bounds* start from something real.

**2.4 — Rejected/counterfactual/excluded is never hidden, only marked.** A rejected trade still shows its real outcome. A non-frozen lookback still shows its real backtest numbers. An excluded partition still gets a visible, explained absence (see 1.4) rather than silently not existing.

---

## 3. Visual & Motion Contract

**3.1 — Color carries fixed meaning, site-wide**, per `app/globals.css`: sage = accepted/positive/taken, rust = rejected/negative/failed, amber = caution/counterfactual/inconclusive, cyan = neutral/informational/frozen-reference. A new Lab does not invent a new meaning for an existing color.

**3.2 — Motion is tied to a state change, never decorative.** A GSAP animation fires because a selection changed, a value updated, or content entered the viewport — the same discipline as the rest of the site's `lib/motion.ts`. Every animation respects `prefers-reduced-motion` through the existing `prefersReducedMotion()` check; there is no second motion system.

**3.3 — Reuse primitives before building new ones.** `ProbabilityMeter` and `FeatureBars` exist specifically so the next Lab that needs "a value against a fixed reference" or "a value within a real range" doesn't reinvent either. A new primitive is justified only when the existing ones genuinely don't fit — not because a slightly different visual treatment would look nicer.

---

## 4. Compliance Checklist

Before a Lab is considered done:

- [ ] Every displayed number traces to a named, real artifact (§1.1)
- [ ] Any new derivation is display-only and has a reconciliation gate that was actually run, with its result recorded (§1.2, §1.3)
- [ ] Partial reconciliation failures are handled by partial publication with an in-artifact exclusion note, not silent inclusion or blanket withholding (§1.4, §1.5)
- [ ] Uses the five-touch-point artifact pipeline, no shortcuts (§1.6)
- [ ] Final holdout SHA-256 checked before and after (§1.7)
- [ ] Shares selection state with any other Lab that needs "which real thing" (§2.1)
- [ ] Frozen values are visually fixed; user-adjustable values are visually distinct the moment they diverge (§2.2)
- [ ] Control bounds/defaults come from real data where real data exists (§2.3)
- [ ] Nothing is hidden for being unflattering — only for being unverifiable (§2.4)
- [ ] Color and motion follow the existing site-wide conventions (§3.1, §3.2)
- [ ] Reuses existing primitives unless they genuinely don't fit (§3.3)

---

## 5. Worked examples

| Clause | Meta-Labeling Lab | Trade Replay |
|---|---|---|
| §1.3 reconciliation gate | `build_candidate_explorer_data.py` asserts Dev + Holdout aggregates before writing | Asserts its window IDs are a subset of the already-verified candidate IDs |
| §1.4 partial publication | Ships Dev (67) + Holdout (7), excludes Validation (26), documented in `candidates.json`'s `partitions_excluded` | Inherits the same boundary automatically (only looks up already-published candidates) |
| §2.1 one selection source | The candidate list *is* the selection | Reuses it via a Snapshot/Replay tab, no second list |
| §2.2 frozen vs. counterfactual | τ=0.50 drawn as a fixed tick on `ProbabilityMeter`, never draggable | The breakout/entry/barrier lines are drawn from real, already-decided values, not user input |
| §3.3 primitive reuse | Introduced `ProbabilityMeter`, `FeatureBars` | Introduced `ReplayChart` (genuinely new: nothing existing draws a price path) |
