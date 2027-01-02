/** Council of AI front door: one proposition, one results surface, distinct next steps. */
import { HomeWatchdog, HomeLearningJourney, HomeJourneyQuestions } from "@/components/home/HomePublicJourney";
import HomeHero from "@/components/home/HomeHero";
import HomeResults from "@/components/home/HomeResults";
import HomeStartHere from "@/components/home/HomeStartHere";
import HomeMine from "@/components/home/HomeMine";
import HomeProducts from "@/components/home/HomeProducts";
import HomeEvidence from "@/components/home/HomeEvidence";
import HomeDevelopers from "@/components/home/HomeDevelopers";
import HomeUpdates from "@/components/home/HomeUpdates";
import { gspcDatasetLd } from "@/lib/datasetSchema";
import "@/styles/home-page.css";

// Retained for source consumers; the detailed proof figures remain on /about/#numbers.
export const HOME_PROOF_IDS = [
  "signed_cards",
  "corrections",
  "mcp_tools",
  "hf_datasets",
];

const HOME_LD = {
  "@context": "https://schema.org",
  "@graph": [
    // The Organization is declared once, in client/index.html; this graph refers to it by @id so the
    // page never carries two versions of the company that disagree.
    { "@id": "https://councilof.ai/#org" },
    {
      "@type": "SoftwareApplication",
      name: "Council of AI — the living board and the record verifier",
      url: "https://councilof.ai/",
      applicationCategory: "DeveloperApplication",
      operatingSystem: "Web",
      publisher: { "@id": "https://councilof.ai/#org" },
      description:
        "Read the live measurement board (GET /api/gspc) and re-verify signed measurement records in the browser. Verification is free and always will be; a rank is never sold. Measurement, not certification.",
    },
    gspcDatasetLd(false),
  ],
};

export default function HomeVerify() {
  return (
    <div className="home-page" data-testid="home-verify">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(HOME_LD) }}
      />
      <HomeHero />
      <HomeResults />
      <HomeStartHere />
      <HomeWatchdog />
      <HomeMine />
      <HomeProducts />
      <HomeLearningJourney />
      <HomeEvidence />
      <section className="hp-section" aria-labelledby="home-evidence-pilot-h" data-testid="home-evidence-pilot">
        <div className="section-shell">
          <div className="hp-section-heading">
            <div><p className="hp-eyebrow">Released software · a buyer-led next step</p><h2 id="home-evidence-pilot-h">When the evidence changes,<br /><span>revisit the decision.</span></h2></div>
            <p className="hp-heading-aside">Run the released x402 comparison, inspect outside reuse of Council evaluation records and test one change in your own workflow. Every example keeps its inputs, scope and open questions visible.</p>
          </div>
          <div className="hp-actions">
            <a href="/pilots/agent-authority/" className="hp-button hp-button-primary">Inspect the product and proof →</a>
            <a href="/pilots/agent-authority/#pilot-plan" className="hp-button hp-button-dark">Scope a buyer pilot →</a>
          </div>
        </div>
      </section>
      <HomeDevelopers />
      <HomeJourneyQuestions />
      <HomeUpdates />
    </div>
  );
}

