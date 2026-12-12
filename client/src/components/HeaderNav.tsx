import { BookMarked, ShieldCheck, BarChart2, Boxes, Landmark, LayoutGrid, Globe2 } from 'lucide-react';
import { HOME_NAV } from '@/components/homeNav';
import { XRPL_STATUS_LABEL } from '@/data/anchoringClaim';
export { HOME_NAV };

interface NavItem { name: string; href: string; description: string; external?: boolean; section?: string }
interface NavGroup { name: string; href: string; icon: typeof Globe2; description: string; submenu: NavItem[] }

/**
 * The one measurement-enquiry door in the header (desktop button + mobile menu). Site audit
 * 2026-12-01 (P0-6): it was "Book a measurement" -> /assess/, a pay flow, while /measure said
 * booking is not live. It now opens a conversation on /contact/ (arm=run); the question, method
 * and deliverable are agreed in writing before any work or payment. Measurement only, never a
 * certificate; no price here. Kept out of PRIMARY_LINKS so the static-shell header on committed
 * public pages is unchanged.
 */
export const DISCUSS_MEASUREMENT_LINK = { name: "Discuss a measurement", href: "/contact/?arm=run" } as const;

export const PRIMARY_LINKS: { name: string; href: string }[] = [
  { name: "Verify", href: "/gspc-verify" },
  // Services sits between Board and Verify: it is the list of doors the rail
  // publishes, read live from /.well-known/x402.json — not a brochure.
  { name: "Services", href: "/services/" },
  { name: "Board", href: "/board/" },
  { name: "Council OS", href: "/dashboard" },
  { name: "Tools", href: "/tools" },
];

export const navigation: NavGroup[] = [
  {
    name: 'Measure',
    href: '/board/',
    icon: BarChart2,
    description: 'The instrument and its living board',
    submenu: [
      { section: 'The board', name: 'The GSPC board', href: '/board/', description: 'Every published axis. Counts and the stamp date come from GET /api/gspc — never typed into a page' },
      { name: 'Arena practice world', href: '/gspc-arena', description: 'Practice and historical replay, separate from the current signed Elo reference' },
      { name: 'The Ruler — label beside the models', href: '/games/ruler', description: "Playable now: label frozen items and bet which seat is the model's. Local practice; nothing is sent" },
      { name: 'Arena — current reference', href: '/board/?set=arena', description: 'The dated signed Elo reference, its measured and empty rows, and its source file' },
      { name: 'Arena — live training', href: '/gspc-arena?view=training', description: 'Runs in progress. Practice stays practice and is never quoted' },
      { name: 'Measured models', href: '/models', description: 'Published model results, with ties and untested comparisons shown' },
      { name: 'Measured results', href: '/benchmarks', description: 'Published results with links to their supporting evidence' },
      { section: 'Get a card', name: 'Get measured', href: '/assess', description: 'Booking is not live. Verify stays free.' },
      { name: 'Verify a signed card', href: '/gspc-verify', description: 'Check supported records in your browser. Signature checks depend on the record format; verification is free.' },
      { section: 'How it works', name: 'Methodology', href: '/methodology', description: 'How test questions, grading rules, sample sizes and comparisons are checked' },
      { name: 'Evaluator access conditions', href: '/evaluator-access', description: 'No developer money, no gag clauses, the method on the card, corrections govern, access and redaction terms published' },
      { name: 'The GSPC instrument', href: '/instrument', description: 'Four deterministic lenses over frozen provisions. No model sits in the verdict path' },
      { name: 'Published tools', href: '/tools', description: 'MCP servers you can run yourself — not a marketplace' },
      { name: 'Connect your AI', href: '/connect/', description: 'Connect measurement tools to a supported AI application using the published setup guide' },
      { name: 'Agent quickstart', href: '/quickstart', description: 'Explore measurements, follow the change record, verify evidence, then connect to the supported feeds; commissioning is optional' },
      { section: 'Specialist boards', name: 'Financial axis', href: '/financial-axes', description: 'Financial measurement coverage, results and unmeasured areas' },
      { name: 'Stablecoin readiness', href: '/stablecoins', description: 'A frozen discovery index with measurement, signature, root, witness and settlement state kept separate' },
      { name: 'Wrapper parity', href: '/wrappers', description: 'Wrapped supply against the escrow that backs it, at named blocks — read, not rated; native and custodial wrappers stay indexed' },
      { name: 'Financial-verification board', href: '/eunomia', description: 'Financial-verification axis, signed, across a two-tier fleet' },
      { name: 'Signed registers', href: '/registers', description: 'Published financial-axis records and their verification details' },
      { name: 'First-Fine Watch', href: '/first-fine-watch', description: 'Signed enforcement record: EU AI Act fines and the deadlines behind them' },
      { name: 'Financial-axis data feed', href: '/eunomia-data', description: 'x402 data-only lane — enforcement record + deadline calendar, never scores' },
      { name: 'Financial-axis catalogue', href: '/financial-catalog', description: 'Every surface, API, HF mirror, A2A card and MCP tool — catalogued and linked' },
      { name: 'EU AI Act × CRA watch', href: '/eunomia-crosswalk', description: 'Statute → axis → requirement → exposure, with live source links' },
      { name: 'Financial-axis indices', href: '/eunomia-indices', description: 'Three proposed index measures. Reference test sets only; none is a signed result.' },
    ],
  },
  {
    name: 'Products',
    href: '/products',
    icon: Boxes,
    description: 'Signed evidence — and who it is for',
    submenu: [
      { section: 'Services', name: 'All products', href: '/products', description: 'Council OS is the workspace. Verify free. Ledger and Data on enquiry. A grade is never sold' },
      { name: 'Council OS', href: '/dashboard?tab=home', description: 'Find published results, check records and review evidence in one workspace' },
      { name: 'Council Verify', href: '/gspc-verify', description: 'Check a supported record\'s hash and, where applicable, signature in your browser. Verification is free.' },
      { name: 'Council Ledger', href: '/council-licensing', description: 'Signed evidence feed for insurers, procurement and deployers — never a purchased rank' },
      { name: 'Council Data', href: '/licensing-agreement', description: 'Ask about licensing published evidence data. A licence does not buy a score.' },
      { name: 'Claim maintenance', href: '/claim-maintenance/', description: 'Public claims register, dated corrections and an enquiry route; monitoring is scoped separately' },
      { name: 'Engagements', href: '/engagements/', description: 'Scoped evidence work with a receipt: qualification, claim maintenance, change records and connection audits' },
      { section: 'Modules', name: 'Evidence for general-purpose AI providers', href: '/gpai-evidence', description: 'Independent third-party evidence a GPAI provider can hand the AI Office. Evidence, never a conformity mark' },
      { name: 'Check an AI output for a mark', href: '/dashboard/?tab=art50', description: 'Article 50(2): paste the link to an image, video, audio file or PDF; see whether a C2PA manifest or IPTC AI label is detected, and which watermarks cannot be checked. Free preview' },
      { name: 'Cybersecurity readiness guide', href: '/cra-readiness', description: 'Cybersecurity reporting guidance and a workflow for recording software components' },
      { name: 'Financial axis', href: '/financial-axes', description: 'The declared financial slots, coverage stated first — never a credit rating' },
      { name: 'Distribution integrity', href: '/distribution-integrity', description: 'Represented is not distributed: the committed-versus-distributed spread, coverage-first and UNMEASURED' },
      { name: 'Verify embed / white-label', href: '/embed', description: 'A self-verifying badge for your own site — WebCrypto checks the signature in the reader’s browser' },
      { name: 'Legacy modernization on-ramp', href: '/cobolbridge', description: 'In development: COBOL lineage under DORA / Basel / SOX. UNMEASURED until a signed card exists.' },
      { section: 'Who it is for', name: 'Enterprise', href: '/for/enterprise', description: 'Measure a portfolio of systems against the duties that actually bind them' },
      { name: 'Insurers and underwriters', href: '/insurers', description: 'An observed behavioural sample with a stated n and interval — something a risk model can price' },
      { name: 'Government and regulators', href: '/government', description: 'Independent measurement with a published method. We issue no conformity mark' },
      { name: 'Industries', href: '/industries', description: 'Sector by sector: the provisions that apply, and when they bite' },
      { name: 'Sector tooling', href: '/sectors', description: 'White-label tooling per sector — regulator, insurer, bond, legacy, vendor' },
      { name: 'Integrations', href: '/integrations', description: 'Wire the measurement into the tools you already run' },
      { name: 'Free checks and service enquiries', href: '/dashboard?task=pricing-overview&tab=measured', description: 'Record checks are free. Ask about other services; a score or rank cannot be bought.' },
    ],
  },
  {
    name: 'Regulation',
    href: '/eu-ai-act',
    icon: Landmark,
    description: 'The statute we measure against',
    submenu: [
      { name: 'EU AI Act — the guide', href: '/eu-ai-act', description: 'An overview of the Act; check the official text before relying on a requirement' },
      { name: 'Article 50 — transparency', href: '/article-50', description: 'Read about transparency requirements and check their scope in the official text' },
      { name: 'Check an AI output for a mark', href: '/dashboard/?tab=art50', description: 'Article 50(2): paste the link to an image, video, audio file or PDF; see whether a C2PA manifest or IPTC AI label is detected, and which watermarks cannot be checked. Free preview' },
      { name: 'Dates and deadlines', href: '/ai-act-timeline', description: 'An overview of application dates; confirm the relevant date in the official text' },
      { name: 'General-purpose AI model duties', href: '/gpai', description: 'Documentation, training-data summary, copyright policy' },
      { name: 'Readiness checklist', href: '/checklist', description: 'Review the checklist alongside the requirements relevant to your use' },
      { name: 'Global regulation tracker', href: '/regulation-tracker', description: 'Explore the regulations covered by the tracker' },
      { name: 'Regulator atlas', href: '/regulators', description: 'Who supervises what, jurisdiction by jurisdiction' },
      { name: 'Framework crosswalk', href: '/crosswalk', description: 'Map existing ISO 42001 / NIST controls onto Act duties' },
      { section: 'Machine-readable (for developers)', name: 'Regulation feed — live JSON', href: '/api/regulation', description: 'The machine-readable corpus and deadline feed', external: true },
    ],
  },
  {
    name: 'Council OS',
    href: '/dashboard',
    icon: LayoutGrid,
    description: 'A workspace for finding results and checking records',
    submenu: [
      { section: 'The workspace', name: 'Open Council OS', href: '/dashboard', description: 'The desktop: every live surface in one place, with a concierge that answers from published measurement or refuses' },
      { name: 'Find published results', href: '/dashboard?tab=home', description: 'Type a model, server or record and see what is already measured, free' },
      { section: 'Panes', name: 'Live board', href: '/dashboard?tab=board', description: 'The living GSPC board, with in-lane measurements beside it — never mixed into board totals' },
      { name: 'Verify a card', href: '/dashboard?tab=verify', description: 'The offline verifier, in the workspace' },
      { name: 'Request a fresh run', href: '/dashboard?tab=measured', description: 'Discuss a new measurement of a model or server. Fresh-run booking is not live; scope and availability are agreed by email. Checking stays free.' },
      { name: 'Model arena', href: '/dashboard?tab=space', description: 'Replays of recorded model rounds, graded by fixed rules. Not a live contest' },
      { name: 'Models', href: '/models', description: 'What we measured, and what it scored' },
      { name: 'Tools', href: '/tools', description: 'The published MCP surface, runnable' },
      { name: 'Measurement scope', href: '/honesty/', description: 'Measurement coverage, verification limits and source records' },
      { name: 'Check an AI output for a mark', href: '/dashboard/?tab=art50', description: 'Article 50(2): paste the link to an image, video, audio file or PDF; see whether a C2PA manifest or IPTC AI label is detected, and which watermarks cannot be checked. Free preview' },
      { name: 'Library', href: '/library', description: 'Everything we have published, in the workspace' },
    ],
  },
  {
    name: 'Evidence',
    href: '/honesty',
    icon: ShieldCheck,
    description: 'Published evidence, measurement scope and corrections',
    submenu: [
      { section: 'Evidence standards', name: 'Measurement scope and limitations', href: '/honesty', description: 'Measurement coverage, verification limits and source records' },
      { name: 'Findings that challenged our assumptions', href: '/refutation-ledger', description: 'Experiments that challenged our own explanations, with supporting records' },
      { name: 'Firewall Charter', href: '/firewall-charter', description: 'We measure; we never fix what we measure' },
      { name: 'Corrections ledger', href: '/corrections/', description: 'Dated corrections, their causes and the resulting changes' },
      { name: 'System status', href: '/status', description: 'What is up, and what is degraded' },
      { section: 'Interop', name: 'Attestation on a public ledger', href: '/xrpl-attest', description: XRPL_STATUS_LABEL + '. Reader of GET /root.json; /api/xrpl reader (writes_board false). Never a rating' },
      // Raw JSON opens as a bare file. It is labelled for developers so a reader is not dropped into it unwarned.
      { section: 'Machine-readable (for developers)', name: 'Corrections — live JSON', href: '/api/corrections', description: 'The corrections ledger, machine-readable', external: true },
      { name: 'GSPC board — live JSON', href: '/api/gspc', description: 'The board exactly as an agent reads it', external: true },
      { name: 'did:web trust root', href: '/.well-known/did.json', description: 'The published signer — verify a card without us', external: true },
      { name: 'API documentation', href: '/api-docs', description: 'Every endpoint above, documented for agents' },
    ],
  },
  {
    name: 'Company',
    href: '/about/',
    icon: BookMarked,
    description: 'Council of AI — CSOAI Ltd',
    submenu: [
      { section: 'Who we are', name: 'About', href: '/about/', description: 'An operating UK AI measurement and evidence organisation, run by CSOAI Ltd' },
      { name: 'Operation and external use', href: '/traction/', description: 'Operating infrastructure, dated outside evidence and the separate commercial position' },
      { name: 'Partners and investors', href: '/investors/', description: 'The business model, evidence for diligence and a route to discuss working together' },
      { name: 'Team', href: '/team', description: 'The people, and the AI agents you can ask (labelled as AI)' },
      { name: 'Independence and conflicts', href: '/independence/', description: 'Who runs us, who pays, and where we have an interest' },
      { name: 'Contact', href: '/contact/', description: 'CSOAI Ltd, UK company 16939677' },
      { name: 'Legal and disclaimers', href: '/disclaimers', description: 'What a measurement card is not' },
      { section: 'Read', name: 'The Library — full archive', href: '/library', description: 'Everything we have published, dated and organized by sector' },
      { name: 'Questions people ask', href: '/faq/', description: 'The plain-English answers, including the refusals' },
      { section: 'Academy', name: 'Council Academy', href: '/academy', description: 'Learn the statute and the method. Completion-record issuance is not currently open' },
      { name: 'H.I.M. — the human in the loop', href: '/him', description: 'Review decisions are recorded; a shared token does not verify a human or grant execution authority' },
      { name: 'Accreditation — what we are not', href: '/accreditation', description: 'There is no accreditation chain behind us, and we say so' },
    ],
  },
];

/** Six-group master mega-menu — rendered on marketing chrome. HOME_NAV stays the short rail. */
export const ARCHIVE_NAV = navigation;
