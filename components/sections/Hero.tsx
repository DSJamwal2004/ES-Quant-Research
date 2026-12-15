"use client";

import { useRef } from "react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { Container } from "@/components/layout/Container";
import { Reveal } from "@/components/motion/Reveal";
import { MetricStat } from "@/components/ui/MetricStat";
import { getOverview, getHoldoutResults, formatPct, formatRatio } from "@/lib/data";
import { prefersReducedMotion } from "@/lib/motion";

const STATUS_ITEMS = [
  { label: "Price data", value: "Synthetic (see notice)" },
  { label: "Protocol 2.0", value: "Frozen" },
  { label: "ML", value: "Meta-labeling" },
];

export function Hero() {
  const overview = getOverview();
  const holdoutMeta = getHoldoutResults().comparative_systems.protocol2_random_forest_meta_model;
  const lifecycle = overview.authoritative_verdict.lifecycle_performance_2020_2026;
  const pathRef = useRef<SVGPathElement | null>(null);

  useGSAP(() => {
    if (!pathRef.current || prefersReducedMotion()) return;
    const length = pathRef.current.getTotalLength();
    gsap.set(pathRef.current, { strokeDasharray: length, strokeDashoffset: length });
    gsap.to(pathRef.current, {
      strokeDashoffset: 0,
      duration: 2.2,
      ease: "power2.inOut",
      delay: 0.3,
    });
  }, []);

  return (
    <section id="overview" className="relative pt-16 pb-24 md:pt-24 md:pb-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.25em] text-signal-cyan mb-5">
            {overview.market}
          </p>
          <h1 className="font-display text-5xl md:text-7xl font-semibold tracking-tight mb-5">
            ES-Quant-Research
          </h1>
          <p className="max-w-2xl text-lg md:text-xl text-paper-dim mb-8">
            A leakage-controlled machine-learning research framework for E-mini S&amp;P&nbsp;500
            futures.
          </p>
        </Reveal>

        <Reveal delay={0.1}>
          <div className="flex flex-wrap gap-3 mb-10">
            {STATUS_ITEMS.map((item) => (
              <div
                key={item.label}
                className="instrument-panel px-4 py-2 flex items-center gap-2 font-mono-tab text-xs"
              >
                <span className="text-paper-dim uppercase tracking-wide">{item.label}</span>
                <span className="text-paper">{item.value}</span>
              </div>
            ))}
            <div className="instrument-panel px-4 py-2 flex items-center gap-2 font-mono-tab text-xs border-signal-amber/60">
              <span className="text-signal-amber uppercase tracking-wide">Final holdout</span>
              <span className="text-signal-amber">Inconclusive</span>
            </div>
          </div>
        </Reveal>

        <Reveal delay={0.12}>
          <div className="mb-12">
            <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-sage mb-4">
              Three parts of this are interactive, not just written
            </p>
            <div className="grid gap-3 sm:grid-cols-3">
              <a
                href="#strategy"
                className="instrument-panel p-4 flex flex-col gap-1.5 hover:border-signal-sage/60 transition-colors group"
              >
                <span className="font-mono-tab text-xs text-signal-sage uppercase tracking-wide">Strategy Lab</span>
                <span className="text-sm text-paper leading-snug">
                  Test lookbacks against the frozen 20-day breakout signal.
                </span>
                <span className="font-mono-tab text-[11px] text-paper-dim group-hover:text-paper transition-colors mt-1">
                  Explore &rarr;
                </span>
              </a>
              <a
                href="#meta-labeling"
                className="instrument-panel p-4 flex flex-col gap-1.5 hover:border-signal-sage/60 transition-colors group"
              >
                <span className="font-mono-tab text-xs text-signal-sage uppercase tracking-wide">Meta-Labeling Lab</span>
                <span className="text-sm text-paper leading-snug">
                  Pick a historical candidate trade and watch the model decide.
                </span>
                <span className="font-mono-tab text-[11px] text-paper-dim group-hover:text-paper transition-colors mt-1">
                  Explore &rarr;
                </span>
              </a>
              <a
                href="#risk"
                className="instrument-panel p-4 flex flex-col gap-1.5 hover:border-signal-sage/60 transition-colors group"
              >
                <span className="font-mono-tab text-xs text-signal-sage uppercase tracking-wide">Risk Simulator</span>
                <span className="text-sm text-paper leading-snug">
                  Size a position live, with the exact frozen formula.
                </span>
                <span className="font-mono-tab text-[11px] text-paper-dim group-hover:text-paper transition-colors mt-1">
                  Explore &rarr;
                </span>
              </a>
            </div>
          </div>
        </Reveal>

        <Reveal delay={0.15}>
          <div className="mb-16 rounded-md border border-hairline bg-panel/60 overflow-hidden">
            <svg
              viewBox="0 0 680 220"
              className="w-full h-auto block"
              role="img"
              aria-label="Stylized illustration of a Donchian channel breakout pattern"
            >
              <line x1="0" y1="158" x2="440" y2="158" stroke="var(--color-hairline)" strokeWidth="1" strokeDasharray="4 4" />
              <path
                ref={pathRef}
                d="M0,180 L40,170 L80,185 L120,165 L160,178 L200,160 L240,172 L280,158 L320,168 L360,155 L400,162 L440,140 L480,110 L520,95 L560,70 L600,55 L640,40 L676,28"
                fill="none"
                stroke="var(--color-signal-cyan)"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <circle cx="440" cy="140" r="4" fill="var(--color-signal-sage)" />
            </svg>
            <p className="px-4 py-2 text-[11px] text-paper-dim font-mono-tab border-t border-hairline">
              Illustrative 20-day Donchian breakout pattern &mdash; stylized, not tick-level trade data.
            </p>
          </div>
        </Reveal>

        <Reveal delay={0.2}>
          <p className="max-w-3xl text-paper-dim mb-10 leading-relaxed">
            {overview.authoritative_verdict.summary}
          </p>
        </Reveal>

        <Reveal delay={0.25}>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 border-t border-hairline pt-8">
            <MetricStat
              value={formatPct(lifecycle.cumulative_return)}
              label="Dev+Val+Holdout return, 2020–2026 (synthetic data)"
              tone="positive"
            />
            <MetricStat value={formatRatio(lifecycle.sharpe_ratio)} label="Trade-sequence return/risk (not a portfolio Sharpe)" tone="positive" />
            <MetricStat
              value={formatPct(holdoutMeta.base_friction.cumulative_return)}
              label="Final holdout return, 2025–2026"
              tone="caution"
            />
            <MetricStat value="Category B" label="Final holdout verdict" tone="caution" />
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
