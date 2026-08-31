import { Container } from "@/components/layout/Container";
import { InstrumentPanel } from "@/components/ui/InstrumentPanel";
import { Reveal } from "@/components/motion/Reveal";
import { getFeatureMetadata } from "@/lib/data";
import type { FeatureDefinition } from "@/lib/types";

const CATEGORY_LABEL: Record<string, string> = {
  returns: "Returns",
  momentum: "Momentum",
  trend: "Trend",
  bollinger: "Bollinger",
  oscillator: "Oscillator",
  volatility: "Volatility",
  volume: "Volume",
};

function groupByCategory(features: FeatureDefinition[]): Record<string, FeatureDefinition[]> {
  const groups: Record<string, FeatureDefinition[]> = {};
  for (const f of features) {
    if (!groups[f.category]) groups[f.category] = [];
    groups[f.category].push(f);
  }
  return groups;
}

export function FeatureCatalog() {
  const { tier_a_features_count, features } = getFeatureMetadata();
  const byCategory = groupByCategory(features);

  return (
    <section id="features" className="border-t border-hairline py-24 md:py-32">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 03 &middot; Features
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            {tier_a_features_count} frozen Tier-A features
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            Every feature the meta-model sees is deterministic and point-in-time, computed
            before the decision bar closes. None were added, removed, or re-weighted after
            the final holdout was read.
          </p>
        </Reveal>

        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3 items-start">
          {Object.entries(byCategory).map(([category, items]) => (
            <Reveal key={category}>
              <InstrumentPanel label={CATEGORY_LABEL[category] ?? category}>
                <ul className="flex flex-col gap-3">
                  {items.map((f) => (
                    <li key={f.name} className="border-t border-hairline first:border-t-0 first:pt-0 pt-3">
                      <span className="font-mono-tab text-sm text-paper">{f.name}</span>
                      <p className="font-mono-tab text-xs text-signal-cyan mt-1 break-words">
                        {f.formula}
                      </p>
                      <p className="text-xs text-paper-dim mt-1">{f.description}</p>
                    </li>
                  ))}
                </ul>
              </InstrumentPanel>
            </Reveal>
          ))}
        </div>
      </Container>
    </section>
  );
}
