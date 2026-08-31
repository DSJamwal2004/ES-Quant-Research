import type { Metadata } from "next";
import type { ReactNode } from "react";
import localFont from "next/font/local";
import { StageRail } from "@/components/navigation/StageRail";
import { SECTIONS } from "@/lib/sections";
import "./globals.css";

// Self-hosted (see app/fonts/README.md): next/font/google would need to
// reach fonts.googleapis.com at build time, which this environment's
// network policy does not allow. Vendoring the variable fonts directly
// avoids that dependency entirely, in production too.
const fraunces = localFont({
  src: [
    { path: "./fonts/Fraunces-Variable.woff2", style: "normal", weight: "300 900" },
    { path: "./fonts/Fraunces-Italic-Variable.woff2", style: "italic", weight: "300 900" },
  ],
  variable: "--font-fraunces",
  display: "swap",
});

const archivo = localFont({
  src: "./fonts/Archivo-Variable.woff2",
  variable: "--font-archivo",
  weight: "100 900",
  display: "swap",
});

const jetbrainsMono = localFont({
  src: "./fonts/JetBrainsMono-Variable.woff2",
  variable: "--font-jbmono",
  weight: "100 800",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ES-Quant-Research \u2014 A leakage-controlled ML research framework for ES futures",
  description:
    "A leakage-controlled machine-learning research framework for E-mini S&P 500 futures: why Protocol 1.0 failed, how Protocol 2.0's Donchian breakout and Random Forest meta-labeling replaced it, and why the sealed final holdout is classified inconclusive.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${fraunces.variable} ${archivo.variable} ${jetbrainsMono.variable}`}
    >
      <body>
        <a href="#main-content" className="skip-link">
          Skip to content
        </a>
        <StageRail sections={SECTIONS} />
        <main id="main-content" className="lg:pl-[var(--rail-width)]">
          {children}
        </main>
      </body>
    </html>
  );
}
