import type { ReactNode } from "react";

interface InstrumentPanelProps {
  label?: string;
  title?: string;
  children: ReactNode;
  className?: string;
}

/**
 * The recurring bordered-module treatment used for every dense table or
 * chart on the site, so information density reads as instrumentation
 * rather than dashboard-card spam.
 */
export function InstrumentPanel({ label, title, children, className = "" }: InstrumentPanelProps) {
  return (
    <div className={`instrument-panel ${className}`}>
      {(label || title) && (
        <div className="flex items-center justify-between gap-4 border-b border-hairline px-4 py-2.5">
          {label && (
            <span className="shrink-0 whitespace-nowrap font-mono-tab text-[11px] uppercase tracking-[0.14em] text-paper-dim">
              {label}
            </span>
          )}
          {title && <span className="text-sm text-paper-dim text-right">{title}</span>}
        </div>
      )}
      <div className="p-4">{children}</div>
    </div>
  );
}
