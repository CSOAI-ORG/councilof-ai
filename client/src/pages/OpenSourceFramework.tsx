import { DeckPage } from "@/components/scrollworld";
import { OPEN_SOURCE_HERO, OPEN_SOURCE_SLIDES, OPEN_SOURCE_NOT_CLAIMED, OPEN_SOURCE_RELATED } from "@/data/deckWorlds/openSource";

/** /open-source — published instruments, software and evidence as a scroll-world. */
export default function OpenSourceFramework() {
  return (
    <DeckPage
      title="Open code and AI evidence | Council of AI"
      description="Explore Council of AI software, measurement instruments, model disclosures and datasets. Connect free tools, inspect published methods and verify supported records."
      hero={OPEN_SOURCE_HERO}
      slides={OPEN_SOURCE_SLIDES}
      notClaimed={OPEN_SOURCE_NOT_CLAIMED}
      related={OPEN_SOURCE_RELATED}
      jsonLd={{
        "@context": "https://schema.org",
        "@type": "TechArticle",
        headline: "Council of AI open code and evidence",
        publisher: { "@type": "Organization", name: "CSOAI Ltd", url: "https://councilof.ai", identifier: "UK Companies House 16939677" },
        about: "Published AI measurement software, instruments, datasets and record verification.",
      }}
    />
  );
}
