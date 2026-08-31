"use client";

import type { ReactNode } from "react";
import { useScrollReveal } from "@/lib/motion";

interface RevealProps {
  children: ReactNode;
  delay?: number;
  y?: number;
  className?: string;
}

/** Fades + rises content into view once on scroll. No-op under reduced motion. */
export function Reveal({ children, delay, y, className = "" }: RevealProps) {
  const ref = useScrollReveal<HTMLDivElement>({ delay, y });
  return (
    <div ref={ref} className={`reveal ${className}`}>
      {children}
    </div>
  );
}
