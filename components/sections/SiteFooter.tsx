import { Container } from "@/components/layout/Container";
import { getOverview } from "@/lib/data";

export function SiteFooter() {
  const overview = getOverview();

  return (
    <footer className="border-t border-hairline py-12">
      <Container>
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6 text-xs text-paper-dim">
          <div>
            <div className="font-display text-paper text-sm mb-1">{overview.project_name}</div>
            <div>Protocol {overview.protocol_version} &middot; {overview.status.replace(/_/g, " ")}</div>
          </div>
          <div className="font-mono-tab">Next.js &middot; TypeScript &middot; Tailwind &middot; GSAP</div>
          <div className="max-w-sm">
            Research project, not investment advice. Nothing here is an offer or
            recommendation to trade any instrument.
          </div>
        </div>
      </Container>
    </footer>
  );
}
