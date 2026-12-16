/**
 * The legacy GitHub account CouncilofAI-CSOAI is unavailable (HTTP 404).
 * CSOAI-ORG is live and publicly reachable to anonymous readers (HTTP 200),
 * so CSOAI-ORG source URLs link directly while CouncilofAI-CSOAI stays suppressed.
 */
const DARK = /^https:\/\/github\.com\/CouncilofAI-CSOAI(\/|$)/i;

export const DARK_SOURCE_NOTE =
  "Source not publicly hosted at present: the legacy GitHub account recorded on this entry is unavailable.";

/** The URL to link, or null when it points into an unavailable account. */
export function publicSourceUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  return DARK.test(url) ? null : url;
}
