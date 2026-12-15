"use client";

import { useId, type ReactNode } from "react";

export function FieldLabel({ htmlFor, children, hint }: { htmlFor: string; children: ReactNode; hint?: string }) {
  return (
    <label htmlFor={htmlFor} className="flex items-baseline justify-between gap-2 text-xs text-paper-dim">
      <span>{children}</span>
      {hint && <span className="font-mono-tab text-[10px] text-paper-dim/70">{hint}</span>}
    </label>
  );
}

const inputCls =
  "mt-1 w-full rounded border border-hairline bg-ink px-2.5 py-1.5 font-mono-tab text-sm text-paper " +
  "focus:border-signal-cyan focus:outline-none disabled:opacity-40";

export function NumberField(props: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
  hint?: string;
  disabled?: boolean;
  /** display multiplier, e.g. 100 to edit a fraction as a percentage */
  scale?: number;
}) {
  const id = useId();
  const scale = props.scale ?? 1;
  const shown = Number.isFinite(props.value) ? +(props.value * scale).toPrecision(10) : "";
  return (
    <div>
      <FieldLabel htmlFor={id} hint={props.hint}>{props.label}</FieldLabel>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        className={inputCls}
        value={shown}
        min={props.min !== undefined ? props.min * scale : undefined}
        max={props.max !== undefined ? props.max * scale : undefined}
        step={props.step}
        disabled={props.disabled}
        onChange={(e) => {
          const v = e.currentTarget.valueAsNumber;
          props.onChange(Number.isFinite(v) ? v / scale : NaN);
        }}
      />
    </div>
  );
}

export function DateField(props: { label: string; value: string | null; onChange: (v: string | null) => void; min?: string | null; max?: string | null }) {
  const id = useId();
  return (
    <div>
      <FieldLabel htmlFor={id}>{props.label}</FieldLabel>
      <input
        id={id}
        type="date"
        className={inputCls}
        value={props.value ?? ""}
        min={props.min ?? undefined}
        max={props.max ?? undefined}
        onChange={(e) => props.onChange(e.currentTarget.value || null)}
      />
    </div>
  );
}

export function SelectField<T extends string>(props: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div>
      <FieldLabel htmlFor={id}>{props.label}</FieldLabel>
      <select
        id={id}
        className={inputCls}
        value={props.value}
        disabled={props.disabled}
        onChange={(e) => props.onChange(e.currentTarget.value as T)}
      >
        {props.options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export function Toggle(props: { label: string; checked: boolean; onChange: (v: boolean) => void; description?: string }) {
  const id = useId();
  return (
    <div className="flex items-start gap-3">
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={props.checked}
        onClick={() => props.onChange(!props.checked)}
        className={`relative mt-0.5 h-5 w-9 shrink-0 rounded-full border transition-colors duration-200 ${
          props.checked ? "border-signal-sage bg-signal-sage/30" : "border-hairline bg-ink"
        }`}
      >
        <span
          aria-hidden="true"
          className={`absolute left-0 top-0.5 h-3.5 w-3.5 rounded-full transition-[translate] duration-200 ${
            props.checked ? "translate-x-[18px] bg-signal-sage" : "translate-x-0.5 bg-paper-dim"
          }`}
        />
      </button>
      <label htmlFor={id} className="cursor-pointer text-sm text-paper">
        {props.label}
        {props.description && <span className="block text-xs text-paper-dim">{props.description}</span>}
      </label>
    </div>
  );
}

export function Section({ title, children, defaultOpen = true, badge }: { title: string; children: ReactNode; defaultOpen?: boolean; badge?: ReactNode }) {
  return (
    <details open={defaultOpen} className="group border-b border-hairline py-3 last:border-b-0">
      <summary className="flex cursor-pointer list-none items-center justify-between font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim hover:text-paper">
        <span className="flex items-center gap-2">
          {title}
          {badge}
        </span>
        <span aria-hidden="true" className="transition-transform duration-200 group-open:rotate-90">›</span>
      </summary>
      <div className="mt-3 grid grid-cols-2 gap-3">{children}</div>
    </details>
  );
}

export function ProvenanceBadge({ provenance }: { provenance: string }) {
  const cls =
    provenance === "real"
      ? "border-signal-sage/60 text-signal-sage"
      : provenance === "synthetic"
        ? "border-signal-amber/70 text-signal-amber"
        : "border-signal-cyan/60 text-signal-cyan";
  return (
    <span className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono-tab text-[10px] uppercase tracking-[0.12em] ${cls}`}>
      {provenance}
    </span>
  );
}

export function QualityBadge({ status }: { status: string }) {
  const cls =
    status === "pass" ? "text-signal-sage" : status === "warn" ? "text-signal-amber" : status === "fail" ? "text-signal-rust" : "text-paper-dim";
  return <span className={`font-mono-tab text-[10px] uppercase tracking-[0.12em] ${cls}`}>quality: {status}</span>;
}
