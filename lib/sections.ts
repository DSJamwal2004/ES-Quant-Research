/**
 * Single source of truth for the research narrative's information
 * architecture. Both the stage rail (navigation) and the page body read
 * from this list, so they can never drift out of sync.
 */
export interface SectionDef {
  id: string;
  label: string;
  /** Groups sections into the research timeline's six stages (00-05). */
  stage: string;
  /** True for sections with genuine client-side interaction (a "Lab").
   *  Drives a distinct treatment in StageRail — see product_ux_audit_labs.md
   *  for why this exists: navigation previously made no distinction between
   *  a Lab and a paragraph. */
  isLab?: boolean;
}

// Mirrors the brief's own canonical "A-J" page structure (section 43) —
// 10 stops. Leakage control lives inside Validation (it's fundamentally
// about how the temporal splits were built); "what ML actually added"
// lives inside Final Holdout (it's the synthesis right after the seal
// opens). Both remain full, clearly-headed sections on the page — they
// just don't each need a separate rail stop.
export const SECTIONS: SectionDef[] = [
  { id: "overview", label: "Overview", stage: "00" },
  { id: "research-evolution", label: "Research Evolution", stage: "01" },
  { id: "strategy", label: "Strategy", stage: "02", isLab: true },
  { id: "meta-labeling", label: "Meta-Labeling", stage: "03", isLab: true },
  { id: "features", label: "Features", stage: "03" },
  { id: "validation", label: "Validation", stage: "04" },
  { id: "risk", label: "Risk", stage: "04", isLab: true },
  { id: "stress-testing", label: "Stress Testing", stage: "04" },
  { id: "final-holdout", label: "Final Holdout", stage: "05" },
  { id: "what-ml-added", label: "What ML Added", stage: "05" },
  { id: "conclusions", label: "Conclusions & Limitations", stage: "05" },
];
