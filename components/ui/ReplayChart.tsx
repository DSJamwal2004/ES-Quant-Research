"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { prefersReducedMotion } from "@/lib/motion";
import type { ReplayBar } from "@/lib/types";

interface ReplayChartProps {
  bars: ReplayBar[];
  signalIndex: number;
  entryPrice: number;
  profitBarrier: number;
  stopBarrier: number;
  side: "long" | "short";
  horizonBars: number;
  won: boolean;
}

const W = 640;
const H = 220;
const PAD_Y = 16;

export function ReplayChart({
  bars,
  signalIndex,
  entryPrice,
  profitBarrier,
  stopBarrier,
  side,
  horizonBars,
  won,
}: ReplayChartProps) {
  const pathRef = useRef<SVGPathElement | null>(null);

  const lows = bars.map((b) => b.low);
  const highs = bars.map((b) => b.high);
  const yMin = Math.min(...lows, stopBarrier, profitBarrier) ;
  const yMax = Math.max(...highs, stopBarrier, profitBarrier);
  const yRange = yMax - yMin || 1;

  const x = (i: number) => (bars.length <= 1 ? 0 : (i / (bars.length - 1)) * W);
  const y = (price: number) => H - PAD_Y - ((price - yMin) / yRange) * (H - PAD_Y * 2);

  const linePath = bars
    .map((b, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(b.close).toFixed(1)}`)
    .join(" ");

  const entryIndex = Math.min(signalIndex + 1, bars.length - 1);
  const resolveIndex = Math.min(signalIndex + 1 + horizonBars, bars.length - 1);

  useEffect(() => {
    if (prefersReducedMotion() || !pathRef.current) return;
    const len = pathRef.current.getTotalLength();
    gsap.set(pathRef.current, { strokeDasharray: len, strokeDashoffset: len });
    gsap.to(pathRef.current, { strokeDashoffset: 0, duration: 1.4, ease: "power2.out" });
  }, [bars, signalIndex]);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label="Price path around this candidate">
      {/* Barrier levels */}
      <line x1={0} y1={y(profitBarrier)} x2={W} y2={y(profitBarrier)} stroke="var(--color-signal-sage)" strokeOpacity={0.4} strokeDasharray="4 4" strokeWidth={1} />
      <line x1={0} y1={y(stopBarrier)} x2={W} y2={y(stopBarrier)} stroke="var(--color-signal-rust)" strokeOpacity={0.4} strokeDasharray="4 4" strokeWidth={1} />
      <text x={4} y={y(profitBarrier) - 4} textAnchor="start" className="fill-signal-sage font-mono-tab" fontSize={9}>
        profit {profitBarrier.toFixed(0)}
      </text>
      <text x={4} y={y(stopBarrier) + 11} textAnchor="start" className="fill-signal-rust font-mono-tab" fontSize={9}>
        stop {stopBarrier.toFixed(0)}
      </text>

      {/* Breakout / entry marker */}
      <line x1={x(signalIndex)} y1={0} x2={x(signalIndex)} y2={H} stroke="var(--color-signal-cyan)" strokeOpacity={0.35} strokeWidth={1} />
      <text x={x(signalIndex)} y={11} textAnchor="middle" className="fill-signal-cyan font-mono-tab" fontSize={9}>
        breakout
      </text>

      {/* Price path (synthetic dataset; see provenance notice) */}
      <path ref={pathRef} d={linePath} fill="none" stroke="var(--color-paper)" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />

      {/* Entry marker */}
      <circle cx={x(entryIndex)} cy={y(bars[entryIndex]?.close ?? entryPrice)} r={3.5} fill="var(--color-signal-cyan)" />

      {/* Resolution marker */}
      <circle
        cx={x(resolveIndex)}
        cy={y(bars[resolveIndex]?.close ?? entryPrice)}
        r={4.5}
        fill={won ? "var(--color-signal-sage)" : "var(--color-signal-rust)"}
        stroke="var(--color-ink)"
        strokeWidth={1.5}
      />

      <text x={W - 4} y={11} textAnchor="end" className="fill-paper-dim font-mono-tab" fontSize={9}>
        {side === "long" ? "LONG" : "SHORT"}
      </text>
    </svg>
  );
}
