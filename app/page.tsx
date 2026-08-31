import { Hero } from "@/components/sections/Hero";
import { ResearchEvolution } from "@/components/sections/ResearchEvolution";
import { StrategyExplorer } from "@/components/sections/StrategyExplorer";
import { MetaLabeling } from "@/components/sections/MetaLabeling";
import { FeatureCatalog } from "@/components/sections/FeatureCatalog";
import { ValidationSection } from "@/components/sections/ValidationSection";
import { LeakageControl } from "@/components/sections/LeakageControl";
import { RiskSection } from "@/components/sections/RiskSection";
import { StressTesting } from "@/components/sections/StressTesting";
import { FinalHoldout } from "@/components/sections/FinalHoldout";
import { WhatMLAdded } from "@/components/sections/WhatMLAdded";
import { Conclusions } from "@/components/sections/Conclusions";
import { SiteFooter } from "@/components/sections/SiteFooter";
import { CandidateBridgeProvider } from "@/lib/candidate-bridge";

export default function HomePage() {
  return (
    <CandidateBridgeProvider>
      <Hero />
      <ResearchEvolution />
      <StrategyExplorer />
      <MetaLabeling />
      <FeatureCatalog />
      <ValidationSection />
      <LeakageControl />
      <RiskSection />
      <StressTesting />
      <FinalHoldout />
      <WhatMLAdded />
      <Conclusions />
      <SiteFooter />
    </CandidateBridgeProvider>
  );
}
