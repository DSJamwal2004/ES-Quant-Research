"use client";

import { useMemo } from "react";
import {
  Area, AreaChart, Brush, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer,
  Scatter, ComposedChart, Tooltip, XAxis, YAxis,
} from "recharts";
import type { EquitySeries, Trade } from "@/lib/lab/types";
import { compactUsd, pct, usd } from "@/lib/lab/format";

const C = {
  grid: "#2a2f3a",
  axis: "#8f8d86",
  strat: "#6fa8c9",
  bench: "#8f8d86",
  dd: "#b8564a",
  bdd: "#c0a374",
  long: "#6fae8c",
  short: "#b8564a",
};

const tooltipStyle = {
  contentStyle: { background: "#1b202c", border: "1px solid #2a2f3a", borderRadius: 4, fontSize: 12 },
  labelStyle: { color: "#e7e5dd", fontFamily: "var(--font-mono)" },
  itemStyle: { fontFamily: "var(--font-mono)" },
};

const axisProps = { stroke: C.axis, tick: { fill: C.axis, fontSize: 11 }, tickLine: false };

function yearTick(d: string) {
  return d.slice(0, 7);
}

export function EquityChart({ eq }: { eq: EquitySeries }) {
  const data = useMemo(
    () => eq.date.map((d, i) => ({ d, strategy: eq.equity[i], benchmark: eq.benchmark[i] })),
    [eq],
  );
  const initial = eq.equity[0];
  return (
    <div className="h-[320px] w-full" role="img" aria-label="Account equity versus buy-and-hold benchmark">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 8 }}>
          <CartesianGrid stroke={C.grid} strokeDasharray="2 4" vertical={false} />
          <XAxis dataKey="d" {...axisProps} tickFormatter={yearTick} minTickGap={48} />
          <YAxis {...axisProps} tickFormatter={(v: number) => compactUsd(v)} width={64} domain={["auto", "auto"]} />
          <Tooltip {...tooltipStyle} formatter={(v) => usd(Number(v))} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <ReferenceLine y={initial} stroke={C.axis} strokeDasharray="3 3" />
          <Line type="monotone" dataKey="benchmark" name="Buy & hold (1× notional)" stroke={C.bench} dot={false} strokeWidth={1.25} isAnimationActive={false} />
          <Line type="monotone" dataKey="strategy" name="Strategy equity" stroke={C.strat} dot={false} strokeWidth={1.75} isAnimationActive={false} />
          {data.length > 60 && <Brush dataKey="d" height={22} stroke={C.axis} fill="#141821" travellerWidth={8} tickFormatter={yearTick} />}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DrawdownChart({ eq }: { eq: EquitySeries }) {
  const data = useMemo(
    () => eq.date.map((d, i) => ({ d, strategy: -eq.drawdown[i], benchmark: -eq.benchmark_drawdown[i] })),
    [eq],
  );
  return (
    <div className="h-[200px] w-full" role="img" aria-label="Drawdown of strategy and benchmark">
      <ResponsiveContainer>
        <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 8 }}>
          <CartesianGrid stroke={C.grid} strokeDasharray="2 4" vertical={false} />
          <XAxis dataKey="d" {...axisProps} tickFormatter={yearTick} minTickGap={48} />
          <YAxis {...axisProps} tickFormatter={(v: number) => pct(v, 0)} width={64} domain={["auto", 0]} />
          <Tooltip {...tooltipStyle} formatter={(v) => pct(Number(v))} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Area type="monotone" dataKey="benchmark" name="Buy & hold drawdown" stroke={C.bdd} fill={C.bdd} fillOpacity={0.08} isAnimationActive={false} />
          <Area type="monotone" dataKey="strategy" name="Strategy drawdown" stroke={C.dd} fill={C.dd} fillOpacity={0.25} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PriceTradesChart({ eq, trades }: { eq: EquitySeries; trades: Trade[] }) {
  const data = useMemo(() => {
    const entries = new Map<string, Trade>();
    for (const t of trades) entries.set(t.entry_date, t);
    return eq.date.map((d, i) => {
      const t = entries.get(d);
      return {
        d,
        close: eq.close[i],
        long: t && t.side === 1 ? t.entry_price : null,
        short: t && t.side === -1 ? t.entry_price : null,
      };
    });
  }, [eq, trades]);
  return (
    <div className="h-[300px] w-full" role="img" aria-label="Price with trade entries">
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 8 }}>
          <CartesianGrid stroke={C.grid} strokeDasharray="2 4" vertical={false} />
          <XAxis dataKey="d" {...axisProps} tickFormatter={yearTick} minTickGap={48} />
          <YAxis {...axisProps} width={64} domain={["auto", "auto"]} tickFormatter={(v: number) => v.toLocaleString()} />
          <Tooltip {...tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line type="monotone" dataKey="close" name="Close" stroke="#e7e5dd" strokeOpacity={0.7} dot={false} strokeWidth={1} isAnimationActive={false} />
          <Scatter dataKey="long" name="Long entry" fill={C.long} shape="triangle" isAnimationActive={false} />
          <Scatter dataKey="short" name="Short entry" fill={C.short} shape="diamond" isAnimationActive={false} />
          {data.length > 60 && <Brush dataKey="d" height={22} stroke={C.axis} fill="#141821" travellerWidth={8} tickFormatter={yearTick} />}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
