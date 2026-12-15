import type { ReactNode } from "react";
import { StageRail } from "@/components/navigation/StageRail";
import { ProvenanceBanner } from "@/components/sections/ProvenanceBanner";
import { SECTIONS } from "@/lib/sections";

export default function NarrativeLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <>
      <StageRail sections={SECTIONS} />
      <main id="main-content" className="lg:pl-[var(--rail-width)]">
        <ProvenanceBanner />
        {children}
      </main>
    </>
  );
}
