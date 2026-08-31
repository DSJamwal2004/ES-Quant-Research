# Product/UX Audit — Does This Feel Like a Lab Yet?

Read-only pass. No files were changed — confirmed by re-checking the final holdout SHA-256 chain against the original session baseline (identical). Every claim below was checked against the actual current source, not recalled from earlier in this engagement.

---

## Verdict

**Not yet. This is a report with three genuinely good widgets in it, not a laboratory.**

The interactivity that exists (Strategy Lab, Meta-Labeling Lab + Trade Replay, Risk Simulator) is real, contract-compliant, and — taken on its own — good work. But "laboratory" is a claim about the *whole visit*, and right now nothing outside those three components knows the other ten exist. A visitor's first impression (Hero) and last impression (Conclusions) are both indistinguishable from a static PDF. The Labs are discovered by scrolling into them, not arrived at.

---

## What's actually working

- **The three Labs are individually strong** and internally consistent with each other: identical kicker treatment (`text-signal-sage`, "X Lab", same tracking/size) across `StrategyExplorer.tsx`, `MetaLabeling.tsx`, and `RiskSection.tsx` — confirmed by direct grep, not assumed.
- **`StageRail.tsx` is well-architected for exactly the fix this audit recommends.** It already reads from one typed `SECTIONS` array (`lib/sections.ts`) with no hardcoded per-section logic — adding a field to that type and branching on it in the rail is a small, contained change, not a rewrite.
- **The underlying data-sharing is already partially there** — Risk Lab's real-trade anchor dropdown draws from the exact same 74 verified candidates Meta-Labeling Lab browses. The connection exists in the data layer; it just isn't surfaced to the visitor yet.

## What's breaking coherence

Measured directly, not estimated: **3 of 13 sections have any client-side state at all** (`StrategyExplorer`, `MetaLabeling`, `RiskSection` — 5, 3, and 6 `useState` calls respectively). The other 10, including `Hero.tsx` and `Conclusions.tsx`, have zero.

- **The Hero never mentions that anything is interactive.** It's word-for-word the same status pills, the same static SVG breakout illustration, the same four-stat grid as the original `design-preview.html` mock. A visitor's very first impression sets the expectation "static report," and nothing downstream tells them that expectation is about to change.
- **Navigation treats a Lab exactly like a paragraph.** `StageRail`'s dots are visually identical whether they point at `Meta-Labeling` (a full interactive detail panel) or `Conclusions & Limitations` (static prose). Grepped every non-Lab section for any mention of "Lab," "interactive," or "explore" — zero hits across all 8 checked, including the footer.
- **"Feature Explorer" isn't one.** Checked directly: zero `useState`, no `"use client"`, a static grouped list. It sits immediately after Meta-Labeling Lab and immediately before Validation — so the one section whose *name* promises interactivity is sandwiched between two sections that actually deliver it, and doesn't. That's a broken promise exactly where a visitor is primed to expect it kept.
- **Nothing closes the loop.** `Conclusions.tsx` has no reference back to what was explored. A visitor who spent ten minutes in the Labs and a visitor who scrolled straight past them arrive at the same closing paragraph.
- **The Labs don't consistently know about each other.** Strategy Lab links forward into Meta-Labeling Lab (one cross-link, added when Strategy Lab was built). Nothing links back, and Risk Lab — despite sharing the identical candidate pool — isn't connected to either.

---

## Ranked recommendations (analysis only — nothing below has been built)

Ordered by impact relative to cost; all are unification changes to the existing three Labs, not a fourth Lab.

1. **Announce the Labs in the Hero.** Highest leverage of anything on this list because it's the one piece of UI every single visitor sees, at second one, before any scroll decision gets made. Doesn't need to be elaborate — even a fourth status pill or one added sentence naming the three Labs and what they let you do would reset the visitor's expectation from "report" to "report with instruments" before they've read a word of the narrative. Low cost: `Hero.tsx` already renders a status-pill row this could extend.

2. **Differentiate Lab stops in `StageRail`.** Second-highest leverage because navigation is the one piece of UI that's *persistent* — visible at every scroll position, the whole visit, not just once. Concretely: add an `isLab` (or similar) field to `SectionDef` in `lib/sections.ts`, and give Lab dots a distinct treatment in the rail (shape, a small persistent label instead of hover-only, or the same sage used in-page for Lab kickers instead of the current uniform cyan-on-active). Low cost, low risk — the component is already a clean, single-source-of-truth consumer of that type.

3. **Stop "Feature Explorer" overpromising.** Immediate, essentially free fix: rename it (e.g. "Feature Reference" or "Feature Catalog") until or unless it's actually built as a Lab. Leaving the name as-is actively works against every other fix on this list, because it teaches a visitor that the site's own "this is interactive" signals aren't reliable — right after two sections where they were.

4. **Give Conclusions a closing synthesis that references the Labs.** Even one paragraph — "if you explored the Meta-Labeling Lab above, you saw directly why only 2 of 7 holdout candidates were taken" — turns the Labs from three isolated detours into a visible throughline the ending pays off. Low cost, meaningfully changes the last thing a visitor reads.

5. **Cross-link the Labs to each other, not just forward.** Meta-Labeling Lab and Risk Lab already share the same 74-candidate pool; nothing currently tells the visitor that. A link from a Meta-Labeling Lab candidate into "size this trade in Risk Lab," and Meta-Labeling linking back to Strategy Lab the way Strategy links forward, would make the shared data model visible instead of coincidental. Lower priority than 1-4 — it mainly serves the already-engaged, multi-minute visitor rather than resetting the first impression.

## One thing this audit is *not* recommending

Splitting the Labs into separate routes/views (the "hybrid architecture" option raised as open in the very first audit of this engagement). Having now built three of them inside the single scroll, I don't think that's the right call: a meaningful part of each Lab's value comes from sitting directly in its narrative context — Strategy Lab's counterfactual framing depends on the sentence right before it, Meta-Labeling Lab's pipeline diagram is the setup its interaction pays off. Splitting into standalone pages would probably cost more coherence than it buys. The five items above — making the single scroll *announce and remember* that it contains Labs — are very likely a better return than fragmenting it.
