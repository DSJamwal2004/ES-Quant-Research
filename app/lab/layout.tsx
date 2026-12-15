import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Research Lab — ES-Quant-Research",
  description: "Configure, run, persist and compare reproducible ES futures strategy experiments.",
};

export default function LabLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <main id="main-content">{children}</main>;
}
