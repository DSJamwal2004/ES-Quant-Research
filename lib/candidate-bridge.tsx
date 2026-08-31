"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { prefersReducedMotion } from "@/lib/motion";

interface CandidateBridgeValue {
  /** The candidate id most recently pushed by another Lab, if any. A
   *  receiving Lab should adopt it once, then it's cleared — this is a
   *  one-shot request, not a permanent binding between Labs. */
  requestedCandidateId: string | null;
  /** Push a candidate id for another Lab to pick up, and scroll to it. */
  requestCandidate: (candidateId: string, targetSectionId: string) => void;
  /** A receiving Lab calls this once it has applied the request. */
  consumeRequest: () => void;
}

const CandidateBridgeContext = createContext<CandidateBridgeValue | null>(null);

/**
 * Wraps the page body so any two Lab sections can hand a candidate id to
 * each other. Deliberately minimal: one nullable id, no persistence, no
 * duplication of candidate data — every Lab still reads the real records
 * from lib/data.ts::getCandidateExplorer() itself.
 */
export function CandidateBridgeProvider({ children }: { children: ReactNode }) {
  const [requestedCandidateId, setRequestedCandidateId] = useState<string | null>(null);

  const requestCandidate = useCallback((candidateId: string, targetSectionId: string) => {
    setRequestedCandidateId(candidateId);
    document
      .getElementById(targetSectionId)
      ?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  }, []);

  const consumeRequest = useCallback(() => setRequestedCandidateId(null), []);

  return (
    <CandidateBridgeContext.Provider value={{ requestedCandidateId, requestCandidate, consumeRequest }}>
      {children}
    </CandidateBridgeContext.Provider>
  );
}

export function useCandidateBridge(): CandidateBridgeValue {
  const ctx = useContext(CandidateBridgeContext);
  if (!ctx) {
    throw new Error("useCandidateBridge must be used within a CandidateBridgeProvider");
  }
  return ctx;
}
