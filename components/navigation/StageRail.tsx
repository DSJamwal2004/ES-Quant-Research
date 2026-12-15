"use client";

import { useEffect, useRef, useState } from "react";
import type { SectionDef } from "@/lib/sections";

interface StageRailProps {
  sections: SectionDef[];
}

/**
 * A persistent left-hand rail that doubles as navigation and a scroll
 * progress indicator: it fills in as the reader moves through the
 * research, echoing a lab notebook's running table of contents.
 *
 * Degrades to a slim top progress bar below the lg breakpoint, per the
 * responsive requirement that navigation stay usable on mobile.
 */
export function StageRail({ sections }: StageRailProps) {
  const [activeId, setActiveId] = useState<string>(sections[0]?.id ?? "");
  const [progress, setProgress] = useState(0);
  const ratios = useRef<Map<string, number>>(new Map());
  const activeIdRef = useRef(activeId);

  useEffect(() => {
    activeIdRef.current = activeId;
  }, [activeId]);

  useEffect(() => {
    const elements = sections
      .map((s) => document.getElementById(s.id))
      .filter((el): el is HTMLElement => el !== null);

    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          ratios.current.set(entry.target.id, entry.intersectionRatio);
        }
        let bestId = activeIdRef.current;
        let bestRatio = 0;
        for (const [id, ratio] of ratios.current) {
          if (ratio > bestRatio) {
            bestRatio = ratio;
            bestId = id;
          }
        }
        if (bestRatio > 0) setActiveId(bestId);
      },
      { threshold: [0, 0.1, 0.25, 0.5, 0.75, 1] }
    );

    elements.forEach((el) => observer.observe(el));

    const onScroll = () => {
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      setProgress(max > 0 ? Math.min(1, Math.max(0, doc.scrollTop / max)) : 0);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", onScroll);
    };
  }, [sections]);

  return (
    <>
      {/* Mobile / tablet: slim fixed progress bar, with Lab tick marks */}
      <div
        className="lg:hidden fixed top-0 left-0 right-0 h-[3px] bg-panel z-50"
        role="progressbar"
        aria-valuenow={Math.round(progress * 100)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Reading progress"
      >
        <div
          className="h-full bg-signal-cyan"
          style={{ width: `${progress * 100}%` }}
        />
        {sections.map((section, i) =>
          section.isLab ? (
            <a
              key={section.id}
              href={`#${section.id}`}
              aria-label={`${section.label} (interactive lab)`}
              className="absolute top-0 h-[18px] w-[18px] -translate-x-1/2 flex items-start justify-center pt-0"
              style={{ left: `${(i / Math.max(1, sections.length - 1)) * 100}%` }}
            >
              <span className="h-[3px] w-[3px] bg-signal-sage" aria-hidden="true" />
            </a>
          ) : null
        )}
      </div>

      {/* Desktop: persistent stage rail */}
      <nav
        aria-label="Research stages"
        className="hidden lg:flex fixed left-0 top-0 h-dvh w-[var(--rail-width)] flex-col items-center justify-between border-r border-hairline py-8 z-50 bg-ink"
      >
        <a
          href="/lab"
          aria-label="Open the Research Lab"
          className="font-mono-tab text-[10px] uppercase tracking-[0.14em] text-signal-sage [writing-mode:vertical-lr] rotate-180 hover:text-paper"
        >
          Research Lab &rarr;
        </a>

        <ol className="flex flex-col gap-4">
          {sections.map((section) => {
            const isActive = section.id === activeId;
            return (
              <li key={section.id}>
                <a
                  href={`#${section.id}`}
                  aria-current={isActive ? "true" : undefined}
                  aria-label={`${section.stage} ${section.label}${section.isLab ? " (interactive lab)" : ""}`}
                  className="group relative flex items-center justify-center py-0.5"
                >
                  {section.isLab && (
                    <span
                      className={`absolute h-3.5 w-3.5 rounded-full border transition-colors duration-300 ${
                        isActive ? "border-signal-sage" : "border-signal-sage/40 group-hover:border-signal-sage/70"
                      }`}
                      aria-hidden="true"
                    />
                  )}
                  <span
                    className={`block h-2 w-2 rounded-full border transition-transform duration-300 ${
                      isActive
                        ? section.isLab
                          ? "bg-signal-sage border-signal-sage scale-125"
                          : "bg-signal-cyan border-signal-cyan scale-125"
                        : "bg-transparent border-paper-dim group-hover:border-paper"
                    }`}
                  />
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute left-6 whitespace-nowrap rounded border border-hairline bg-panel-raised px-2 py-1 font-mono-tab text-[10px] text-paper opacity-0 transition-opacity duration-150 group-hover:opacity-100 flex items-center gap-1.5"
                  >
                    {section.isLab && (
                      <span className="text-signal-sage uppercase tracking-wide">Lab</span>
                    )}
                    {section.stage} &middot; {section.label}
                  </span>
                </a>
              </li>
            );
          })}
        </ol>

        <div className="relative h-24 w-px bg-hairline overflow-hidden" aria-hidden="true">
          <div
            className="absolute top-0 left-0 w-full bg-signal-cyan"
            style={{ height: `${progress * 100}%` }}
          />
        </div>
      </nav>
    </>
  );
}
