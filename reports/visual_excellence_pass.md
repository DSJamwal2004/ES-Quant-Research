# Visual Excellence Pass — Final Report

## Method

This pass used a real browser, not code inspection alone. `npm run build && npm run start` served the production build locally; Playwright drove headless Chromium (already present in this environment at `/opt/pw-browsers`) to capture actual screenshots at desktop (1440&times;900) and mobile (390&times;844) viewports, at rest and mid-interaction (candidate selected, Replay tab open, cross-Lab jump completed). Every finding below was seen, not inferred — several would not have been caught by typecheck, lint, or a build pass, which is exactly why this pass exists as a distinct step.

---

## The 10 highest-impact fixes

**1. Six literal `\uXXXX` escape sequences were visibly broken text.** `title="...\u2014..."` and similar, written as bare JSX attributes rather than JS expressions, don't get escape-processed by JSX — they rendered as the literal characters `\u2014` on the page. Confirmed on screen in two places before fixing: the Risk section showed **"1\u20132"** where "1–2" was intended, and **"Validation, 15 real trades \u2014 shown exactly as published"**. Found and fixed all six instances project-wide (Hero, Meta-Labeling, Risk, Strategy Lab) by writing the real characters directly instead of escape sequences. Two of the six predate this engagement's changes — worth noting plainly rather than only claiming credit for the ones introduced this session.

**2. Cross-Lab transitions landed on a section's static header, not its controls.** Clicking "Use this candidate in Risk Simulator" from Meta-Labeling Lab scrolled to `#risk` — the frozen-reference panel at the top of the section — leaving the actual sliders and the candidate that was just handed over roughly 700px further down, out of view. Gave the Risk Lab's own interactive block a dedicated `id="risk-lab"` and pointed the cross-Lab link at it directly. Re-verified by actually clicking through it: the jump now lands on the sliders with "Loaded from Meta-Labeling Lab" visible immediately.

**3. Trade Replay's barrier labels collided with the entry/resolution markers.** For short-horizon trades (resolution close to the entry, both near the right edge of the window), the "profit" price label — anchored to the chart's right edge — landed directly on top of the resolution dot. Moved both barrier labels to the left edge (always clear, since the 20-bar lead-in guarantees empty space there) and moved the LONG/SHORT tag to the right edge to avoid a new collision with it.

**4. The Hero's Lab-announcement cards sat too close to the fold.** In a real 1440&times;900 capture they were technically visible, but with very little margin — enough that real browser chrome (address bar, bookmarks bar, OS taskbar) would push them below the fold on many actual devices. Trimmed redundant top padding and margins above them (kicker, H1, lede, status pills each lost a size step); the illustrative breakout chart below is now also substantially visible in the same shot, which it wasn't before.

**5. Both flagship Labs left visible dead space in a shorter panel next to a taller one.** Meta-Labeling Lab's candidate list and Risk Lab's output panel were both stretched by default grid behavior to match a taller sibling, leaving empty space at the bottom of the shorter one. Added `items-start` to both two-column grids so each panel sizes to its own content — confirmed in the after-screenshots, both panels now end where their content ends.

**6. The Feature Catalog read as sparse immediately after the dense Meta-Labeling Lab.** Uneven category sizes (1 item vs. 3 vs. 2) combined with generous spacing produced a lot of empty black space right after the richest part of the page. Tightened list-item spacing and added thin dividers between entries within a category, so a 1-item card reads as intentionally compact rather than emptied out.

**7. The Risk Lab's formula readout showed an unlabeled number that didn't match the slider above it.** The realized-vol slider is explicitly labeled "(20d, daily)"; the live formula line beneath it showed the *annualized* figure (correctly — that's what the formula uses) with no qualifier, so the same underlying quantity appeared as two different numbers (e.g. 0.34% vs. 5.40%) close together with nothing explaining why. Added "annualized" inline at the point of display.

**8. `InstrumentPanel`'s label wrapped awkwardly whenever paired with a longer title.** Seen on the Risk section's "Published sizing" panel: the short kicker-style label broke onto two lines while the longer title sat next to it. Fixed once, in the shared primitive (`shrink-0 whitespace-nowrap` on the label, right-aligned wrapping on the title) — this improves every panel that uses both props, not just the one that surfaced it.

**9. The Final Holdout seal read as visually equivalent to every other bordered panel on the site**, despite being the single most important, immutable result. Gave it a subtle amber-tinted border and glow (matching its own "Category B" verdict color) and a small "SEALED &middot; READ ONCE" tag — ceremony appropriate to what it is, with zero new interactivity, consistent with the standing instruction that the holdout must never feel like a Lab.

**10. The mobile Lab tick-marks had a 3px-wide tap target.** Confirmed directly from the rendered HTML, not just the CSS source — a 3&times;3px hit area is far below any usable touch-target guideline. Widened the actual tap target to 18&times;18px (extending only downward from the progress bar, since it sits at the very top of the viewport and can't extend upward without going off-screen) while keeping the visible mark itself thin.

---

## One thing investigated and *not* claimed as fixed

A repeating visual artifact appears at the very top few pixels of the mobile viewport, before any content. I traced it with `document.elementFromPoint()` sampling across that region rather than guessing from the screenshot alone — it did not resolve to any element in this application's DOM, on a fresh load, before or after every other fix in this pass. It's most likely a font-rasterization or headless-capture artifact rather than a bug in this codebase, but I'm not confident enough in that explanation to call it fixed, so it isn't included in the 10 above. Flagging it honestly rather than silently dropping it or claiming a fix I couldn't verify.

---

## Tests

| Check | Result |
|---|---|
| `npx tsc --noEmit` | Clean |
| `npm run lint` | Clean |
| `npm run build` | Clean — `/` still `○ Static`, 15 API routes unchanged |
| `python3 -m pytest -q` | 171 passed, 3 failed — the same 3 pre-existing, environment-only failures as every prior pass |
| Final holdout SHA-256 (both files, all three published locations) | Checked before and after — byte-identical to the original baseline from the start of this engagement |

No product concept was added. No file under `src/`, `scripts/` (research scripts), `experiments/`, `artifacts/`, or `configs/` was touched — every change in this pass is `app/`, `components/`, or nothing (some fixes were plain string edits with no logic change at all).
