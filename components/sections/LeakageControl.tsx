import { Container } from "@/components/layout/Container";
import { Reveal } from "@/components/motion/Reveal";
import { getOverview, getModelMetadata } from "@/lib/data";

const PARTITIONS = [
  { key: "train", label: "Train" },
  { key: "development", label: "Development" },
  { key: "validation", label: "Validation" },
  { key: "final_holdout", label: "Final Holdout" },
] as const;

export function LeakageControl() {
  const { partitions } = getOverview();
  const model = getModelMetadata();

  return (
    <section id="leakage-control" className="border-t border-hairline py-24 md:py-32 bg-panel/40">
      <Container>
        <Reveal>
          <p className="font-mono-tab text-xs uppercase tracking-[0.2em] text-signal-cyan mb-3">
            Stage 04 &middot; Leakage Control
          </p>
          <h2 className="font-display text-3xl md:text-5xl font-semibold mb-4">
            The model never gets to see the future.
          </h2>
          <p className="max-w-2xl text-paper-dim mb-12">
            Every split is temporal, not random. Each stage trains and is evaluated strictly
            after the one before it &mdash; and the final holdout is read exactly once.
          </p>
        </Reveal>

        <Reveal>
          <div className="flex flex-col md:flex-row gap-px bg-hairline border border-hairline rounded-md overflow-hidden mb-10">
            {PARTITIONS.map((p, i) => {
              const isHoldout = p.key === "final_holdout";
              return (
                <div key={p.key} className={`flex-1 p-5 ${isHoldout ? "bg-panel-raised" : "bg-panel"}`}>
                  <div className="font-mono-tab text-[11px] text-paper-dim mb-1">0{i}</div>
                  <div className="text-sm font-semibold mb-1 flex items-center gap-2">
                    {p.label}
                    {isHoldout && <span aria-hidden="true">🔒</span>}
                  </div>
                  <div className="font-mono-tab text-xs text-paper-dim">{partitions[p.key]}</div>
                </div>
              );
            })}
          </div>
        </Reveal>

        <Reveal>
          <div className="grid gap-8 md:grid-cols-2 max-w-3xl">
            <div>
              <h3 className="text-sm font-semibold text-signal-cyan mb-2">Decision vs. execution</h3>
              <p className="text-sm text-paper-dim">
                The signal is decided at <span className="font-mono-tab text-paper">Close[t]</span>{" "}
                using only information available up to that bar. The trade executes at{" "}
                <span className="font-mono-tab text-paper">Open[t+1]</span> &mdash; a full bar
                later, closing off same-bar lookahead.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-semibold text-signal-cyan mb-2">One-time read</h3>
              <p className="text-sm text-paper-dim">
                The final holdout ({partitions.final_holdout}) was evaluated once and is not
                reopened, recomputed, or tuned against &mdash; regardless of the result.
                Primary strategy: {model.primary_strategy.name}.
              </p>
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
