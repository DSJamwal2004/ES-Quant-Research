"use client";

/**
 * lib/motion.ts
 * ---------------------------------------------------------------------------
 * Central GSAP setup. Motion communicates cause -> effect (a reveal, a
 * drawn signal path, a counted-up metric) — it never runs merely to look
 * busy, and it always respects prefers-reduced-motion.
 */

import { useRef, type RefObject } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

if (typeof window !== "undefined") {
  gsap.registerPlugin(ScrollTrigger, useGSAP);
}

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

interface ScrollRevealOptions {
  y?: number;
  duration?: number;
  delay?: number;
  start?: string;
}

/**
 * Attaches a fade + rise reveal, triggered once when the element scrolls
 * into view. With reduced motion, the element is simply left at its
 * resting (fully visible) state defined by `.reveal` in globals.css.
 */
export function useScrollReveal<T extends HTMLElement>(
  options?: ScrollRevealOptions
): RefObject<T | null> {
  const ref = useRef<T | null>(null);

  useGSAP(
    () => {
      if (!ref.current || prefersReducedMotion()) return;

      gsap.fromTo(
        ref.current,
        { opacity: 0, y: options?.y ?? 24 },
        {
          opacity: 1,
          y: 0,
          duration: options?.duration ?? 0.8,
          delay: options?.delay ?? 0,
          ease: "power3.out",
          scrollTrigger: {
            trigger: ref.current,
            start: options?.start ?? "top 85%",
            toggleActions: "play none none none",
          },
        }
      );
    },
    { scope: ref }
  );

  return ref;
}

export { gsap, ScrollTrigger };
