# P2.5 — Product Coherence Pass: Final Report

## Product Coherence Changes

Five changes, each targeting one specific gap the prior audit measured (not estimated) against the actual source. Nothing here is a new Lab, a research change, or a holdout-adjacent change.

## Hero Changes

`Hero.tsx` gained one new block, placed right after the status pills and before the illustrative breakout image — inside the first viewport on most screens, before any scroll decision. Three `instrument-panel`-styled cards (matching the site's existing research-UI language, not a SaaS button row), each linking to a real anchor (`#strategy`, `#meta-labeling`, `#risk`) with a one-line description of what that Lab actually does. Kicker line: *"Three parts of this are interactive, not just written."* Nothing about the rest of the Hero (title, lede, illustration, stat grid) was touched.

## Navigation Changes

`lib/sections.ts` gained an `isLab?: boolean` field on `SectionDef`, set on `strategy`, `meta-labeling`, and `risk`. `StageRail.tsx` reads it directly — no logic duplicated:

- **Desktop rail**: Lab dots get a persistent sage ring around them (visible at all times, not only on hover/active), and their tooltip gets a small "LAB" tag ahead of the stage/label text. Narrative dots are unchanged.
- **Mobile**: the slim progress bar gained small sage tick marks at each Lab's approximate scroll position — addressing the audit's explicit "do not simply hide the Lab distinction on mobile," since the desktop rail doesn't render below `lg`.

The scroll-progress function of the rail (which the component's own doc-comment calls out as core to its design) is unchanged — this was a treatment change, not a restructure, per the contract's "extend, don't replace" principle.

## Feature Section Decision

**Option A (rename), as the audit recommended** — but with a correction to the audit's own framing, found while implementing it: "Explorer" never actually appeared in any visitor-facing text. It only existed in the component name (`FeatureExplorer`), the file name, and one internal accessor name. The rendered heading was already the honest *"13 frozen Tier-A features."* So this was a code-hygiene fix, not a copy fix — `FeatureExplorer.tsx` is now `FeatureCatalog.tsx` (component, file, and `page.tsx` import all updated), which matters for whoever reads this code next, but changes nothing a site visitor sees. Worth recording precisely rather than letting the earlier, slightly overstated framing stand.

## Cross-Lab Navigation

Three links, two of which turned out not to need any new plumbing:

- **Meta-Labeling ⇄ Trade Replay** ("Replay this trade →" / "Inspect model decision →"): since Trade Replay is already a view mode inside Meta-Labeling Lab's own detail panel (a P2 architecture decision made specifically to avoid a second candidate picker), both directions are just `setView(...)` calls on state that already existed. No cross-component work required — worth noting since the spec described these as if they were symmetric with the third link, and they're not.
- **Meta-Labeling → Risk Simulator** ("Use this candidate in Risk Simulator →"): this one is genuinely cross-component and required the shared state described below.

## Shared Candidate State

New file: `lib/candidate-bridge.tsx` — a single React Context (`CandidateBridgeProvider` / `useCandidateBridge`), holding one nullable `requestedCandidateId` plus `requestCandidate(id, targetSectionId)` and `consumeRequest()`. No new dependency, no URL state, no global store — Context was explicitly permitted and is the simplest thing that works here. `page.tsx` now wraps its body in the provider (confirmed this doesn't break static prerendering — `/` is still `○ Static` after the change, checked directly in the build output, not assumed).

Mechanically: Meta-Labeling Lab calls `requestCandidate` on click, which sets the shared id and smooth-scrolls to `#risk`. Risk Simulator adopts it using React's *"adjust state while rendering"* pattern (comparing against a locally-tracked last-handled id) rather than inside a `useEffect` — the first implementation used an effect and ESLint's `set-state-in-effect` rule correctly flagged it; this was the right response to that, not a rule to silence. The hand-off is one-shot: Risk Simulator shows a "Loaded from Meta-Labeling Lab" badge that clears the moment any slider is touched manually, so the two Labs are connected without being permanently bound together.

Per the data-integrity rule stated in this task: only the 74 already-verified Development + Final Holdout candidates are reachable through this bridge. Validation was never wired into the candidate explorer in the first place, so there was nothing to exclude specially here — the boundary is inherited, not re-implemented.

## Conclusions Changes

`Conclusions.tsx` gained one static block, before the existing learnings grid: a short paragraph naming what each of the three Labs shows (Meta-Labeling → what the model decided, Trade Replay → how one candidate evolved, Risk Simulator → how a decision becomes an executable position), with real anchor links back to each, then transitioning into the existing "what the research actually showed" content. It's unconditional — doesn't check whether the visitor actually used any Lab, per the instruction not to make this depend on mutable client state.

## Tests

| Check | Result |
|---|---|
| `npx tsc --noEmit` | Clean |
| `npm run lint` | Clean (one real `react-hooks/set-state-in-effect` error surfaced and was fixed by restructuring, not suppressing) |
| `npm run build` | Clean. `/` still prerenders `○ Static` with the new Context provider in place. 15 API routes, unchanged from before this pass. |
| `python3 -m pytest -q` | 171 passed, 3 failed — the same 3 pre-existing, environment-only failures as every prior pass in this engagement |
| Final holdout SHA-256 (both files, all three published locations) | Checked before and after — byte-identical to the original baseline recorded at the very start of this engagement |

No Python file, `experiments/` file, `artifacts/` file, or `configs/` file was touched this pass — everything above is `app/`, `components/`, and `lib/` only.

**What wasn't verified**: this environment has no browser/screenshot tool, so nothing above is a visual QA pass — spacing, the Hero card row's actual felt integration, and mobile rendering are confirmed to *build and typecheck correctly*, not confirmed to *look right*. Flagged the same way in every prior pass of this engagement, for the same reason.

## Research Integrity

Explicitly confirmed:
- **Protocol 2.0: unchanged.** No file under `src/`, `scripts/` (research scripts), `configs/`, or `data/` was modified.
- **Final holdout: unchanged.** SHA-256 identical to the original baseline, re-checked after this pass.
- **Validation candidate-level data: still withheld.** Not reintroduced anywhere, including through the new cross-lab bridge — the bridge only ever carries ids that already exist in the 74-candidate published set.
- **No research rerun.** No script under `scripts/` that touches TRAIN/DEV/VALIDATION/HOLDOUT data or refits any model was executed this pass.
- **No research artifacts modified.** `experiments/`, `artifacts/`, and `app/api/data/*.json` are byte-identical to their state at the end of the Risk Simulator pass.

## Recommendation

**Structurally and functionally, yes** — every specific gap the prior audit measured now has a working fix, not just a described one: the Hero announces the Labs before any scroll decision, the rail persistently distinguishes them (on both desktop and mobile), the one section whose internal naming didn't match its behavior has been corrected, the ending explicitly references what was explorable, and two of the three Labs now share real state rather than being coincidentally similar.

The one honest caveat: everything above was verified by type-checking, linting, a successful production build, and careful manual tracing of the new state logic — not by looking at the rendered page, because no browser tool is available in this environment. If another pass is warranted, it should be a **visual/felt-experience review** (does the Hero block actually read as integrated, does the rail's new ring treatment feel restrained or busy, does the mobile tick-mark bar work at real phone widths) rather than another information-architecture audit — the IA question this pass was asked to close, is closed, pending that visual check.
