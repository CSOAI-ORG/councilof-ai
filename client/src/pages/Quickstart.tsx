import { useEffect, useState } from "react";
import { Helmet } from "react-helmet-async";
import { Link } from "wouter";
import DocMeta from "@/components/docs/DocMeta";

/**
 * /quickstart — the public supply path: measurements, changes, verification and supported feeds.
 * Commissioning is an optional later step. The door and tool lists are read from the live manifest;
 * nothing here types an amount or a count.
 *
 * Section 5 walks ONE worked example door (request-attestation, which the manifest lists) through
 * discover → request → 402 → settle → receive → verify, so every command copy-pastes. Response
 * shapes were taken from live calls on 2026-09-14, except "receive", which is read from
 * functions/api/request-attestation.ts and labelled as such. Amounts and counts in those shapes are
 * placeholders; the page reads the live 402 in the browser and shows accepts[0] from it.
 * Companion: /quickstart.json. Offline checker: /verifier/card-v0-verify.mjs.
 */
const CANONICAL = "https://councilof.ai/quickstart/";
const MANIFEST = "/.well-known/x402.json";
const MCP_URL = "https://councilof.ai/mcp";
const EXAMPLE_DOOR = "/api/request-attestation?subject=qwen2.5:7b";

const PAGE_DESCRIPTION =
  "How an agent explores Council of AI measurements, follows the public change record, verifies signed evidence, and accesses supported feeds. Commissioned outputs are an optional later step.";

const PAGE_LD = {
  "@context": "https://schema.org",
  "@type": "HowTo",
  name: "Agent quickstart — explore, follow changes, verify, connect",
  description: PAGE_DESCRIPTION,
  url: CANONICAL,
  step: [
    { "@type": "HowToStep", name: "Explore measurements", text: "GET /api/gspc — read the current public measurement board and its honest empty states." },
    { "@type": "HowToStep", name: "See what changed", text: "GET /api/feed.xml — follow published measurement, correction and regulation-change events." },
    { "@type": "HowToStep", name: "Verify evidence", text: "For a signed measurement card, check its signature; verify inclusion only when a proof is supplied. Other artifact types require their own checks." },
    { "@type": "HowToStep", name: "Access supported feeds", text: "Read /.well-known/x402.json for supported doors and use the canonical MCP endpoint for tool discovery." },
    { "@type": "HowToStep", name: "Commission an output", text: "Optionally: discover → request → 402 → settle (non-self wallet) → receive → verify. Self-settlements and zero-value settlements are recorded but never counted as buyers (/api/revenue settled_usdc.excludes_self)." },
    { "@type": "HowToStep", name: "Correct", text: "If a read is wrong, the correction path is public and the correction is published beside the record." },
  ],
};

type Resource = { url: string; method?: string; description?: string; paid_for?: string; indexed_in?: string[] | string; note?: string };
type Manifest = {
  resources?: Resource[];
  mcp?: { url?: string; transport?: string; free_tools?: string[]; paid_tools?: string[] };
  verify?: string | Record<string, unknown>;
  explainer?: string;
  one_line?: string;
  network?: string;
  asset?: string;
  scheme?: string;
  x402Version?: number;
};

async function readJson(url: string, signal: AbortSignal): Promise<unknown | null> {
  try {
    const r = await fetch(url, { signal, headers: { accept: "application/json" } });
    if (!r.ok) return null;
    return await r.json();
  } catch {
    return null;
  }
}

type Accept = { scheme?: string; network?: string; asset?: string; payTo?: string; amount?: string; maxAmountRequired?: string; maxTimeoutSeconds?: number };

/** A 402 is the expected answer from a paid door, so this reader accepts it instead of treating it as an error. */
async function readChallenge(url: string, signal: AbortSignal): Promise<{ x402Version?: number; accepts?: Accept[] } | null> {
  try {
    const r = await fetch(url, { signal, headers: { accept: "application/json" } });
    if (r.status !== 402) return null;
    const j = (await r.json()) as { x402Version?: number; accepts?: Accept[] };
    return Array.isArray(j.accepts) ? j : null;
  } catch {
    return null;
  }
}

const Code = ({ children }: { children: string }) => (
  <pre tabIndex={0} role="region" aria-label="Scrollable code example" className="mt-3 overflow-x-auto rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs leading-6 text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700">
    <code>{children}</code>
  </pre>
);

function pathOf(url: string): string {
  try {
    const u = new URL(url);
    return u.pathname + u.search;
  } catch {
    return url;
  }
}

export default function Quickstart() {
  const [manifest, setManifest] = useState<Manifest | null | undefined>(undefined);
  const [challenge, setChallenge] = useState<{ x402Version?: number; accepts?: Accept[] } | null | undefined>(undefined);
  const [manifestAttempt, setManifestAttempt] = useState(0);
  const [challengeAttempt, setChallengeAttempt] = useState(0);

  useEffect(() => {
    const c = new AbortController();
    setManifest(undefined);
    void (async () => {
      const m = (await readJson(MANIFEST, c.signal)) as Manifest | null;
      setManifest(m && Array.isArray(m.resources) ? m : null);
    })();
    return () => c.abort();
  }, [manifestAttempt]);

  useEffect(() => {
    const c = new AbortController();
    setChallenge(undefined);
    void (async () => setChallenge(await readChallenge(EXAMPLE_DOOR, c.signal)))();
    return () => c.abort();
  }, [challengeAttempt]);

  const resources = manifest?.resources ?? [];
  const liveAccept = challenge?.accepts?.[0];
  const freeTools = manifest?.mcp?.free_tools ?? [];
  const paidTools = manifest?.mcp?.paid_tools ?? [];
  const mcpUrl = manifest?.mcp?.url ?? MCP_URL;
  const verifyUrl = typeof manifest?.verify === "string" ? manifest.verify : "/gspc-verify";

  return (
    <section className="min-h-screen bg-slate-50 text-slate-950">
      <Helmet>
        <script type="application/ld+json">{JSON.stringify(PAGE_LD)}</script>
      </Helmet>

      <header className="border-b border-emerald-200 bg-white px-5 py-14 text-slate-950">
        <div className="mx-auto max-w-7xl">
          <nav aria-label="Breadcrumb" className="text-sm text-slate-600">
            <Link href="/" className="underline decoration-emerald-600 underline-offset-4 hover:text-emerald-800">Council of AI</Link>
            <span aria-hidden="true" className="px-2">/</span>
            <Link href="/services" className="underline decoration-emerald-600 underline-offset-4 hover:text-emerald-800">Services</Link>
            <span aria-hidden="true" className="px-2">/</span>
            <span>Quickstart</span>
          </nav>
          <p className="mt-8 font-mono text-xs font-bold uppercase tracking-[0.2em] text-emerald-800">For agents and the people who run them</p>
          <h1 className="mt-3 max-w-4xl text-4xl font-black tracking-tight sm:text-5xl">
            Explore measurements, see what changed, verify evidence, then connect a supported feed.
          </h1>
          <div className="max-w-3xl"><DocMeta updated="2026-11-30" slug="quickstart" /></div>
          <p className="mt-5 max-w-3xl text-base leading-7 text-slate-700 sm:text-lg">
            Start with the public evidence. The board, change feed and verification path are open reads.
            The supported door and tool lists below come from the live manifest. Commissioning is optional
            and comes after those reads; any amount lives only in the door's 402 challenge.
          </p>
          <div className="mt-6 flex flex-wrap gap-3 text-sm font-semibold">
            <a className="rounded-lg bg-emerald-800 px-4 py-2.5 text-white hover:bg-emerald-900" href="/dashboard?tab=board">Explore measurements</a>
            <a className="rounded-lg border border-emerald-700 px-4 py-2.5 text-emerald-900 hover:bg-emerald-50" href="/press">See what changed</a>
            <a className="rounded-lg border border-emerald-700 px-4 py-2.5 text-emerald-900 hover:bg-emerald-50" href={verifyUrl}>Verify evidence</a>
            <a className="rounded-lg border border-emerald-700 px-4 py-2.5 text-emerald-900 hover:bg-emerald-50" href="#supported-feeds">Access supported feeds</a>
          </div>
        </div>
      </header>

      <section aria-labelledby="s1" className="mx-auto max-w-4xl px-5 py-10">
        <h2 id="s1" className="text-2xl font-bold">1 · Explore measurements</h2>
        <p className="mt-3 leading-7 text-slate-700">
          Read the current board before choosing an integration or commissioning an output. The response carries the public count line, each axis state and the evidence links the board can support.
        </p>
        <Code>{`curl -s https://councilof.ai/api/gspc | jq '{public_count: .totals.public_count, public_leader_count: .totals.public_leader_count, axes: [.axes[] | {axis, status, n, evidence_url}]}'`}</Code>
      </section>

      <section aria-labelledby="s2" className="mx-auto max-w-4xl px-5 py-10">
        <h2 id="s2" className="text-2xl font-bold">2 · See what changed</h2>
        <p className="mt-3 leading-7 text-slate-700">
          The state-change feed carries measurement, correction and regulation-change events. Historical items keep their dated wording; use the live board for current totals.
        </p>
        <Code>{`curl -s https://councilof.ai/api/feed.xml`}</Code>
        <p className="mt-3 text-sm text-slate-600">
          <a href="/research/evidence-replay/" className="underline decoration-emerald-600 underline-offset-4">
            Replay the evidence behind a change
          </a>
          {" "}with pinned regulatory, benchmark and ledger examples.
        </p>
      </section>

      <section aria-labelledby="s3" className="mx-auto max-w-4xl px-5 py-10">
        <h2 id="s3" className="text-2xl font-bold">3 · Verify evidence — signature, then inclusion</h2>
        <p className="mt-3 leading-7 text-slate-700">
          Start with the artifact type. For a signed measurement card, check its Ed25519 signature with the published DID key.
          If it has a Merkle inclusion proof, verify that proof against a published root that contains it; a staged card is not
          yet included. Other deliverables have their own receipts and checks. A valid signature or root protects the record,
          not the truth of a measurement, so read its evidence and correction history too. An OTS calendar receipt is not a
          Bitcoin confirmation.
        </p>
        <Code>{`curl -s https://councilof.ai/root.json | jq '{card_count, merkle_root, as_of}'
curl -s https://councilof.ai/interop/root-witness-pointer.json | jq '.witnesses'   # OTS (Bitcoin) + Rekor`}</Code>
        <p className="mt-3 text-sm text-slate-600">
          In a browser: <Link href={verifyUrl} className="underline decoration-emerald-600 underline-offset-4">{verifyUrl}</Link> recomputes the signature
          client-side. In MCP: the verify tools the manifest names.
        </p>
        <aside id="correction-replay" className="mt-5 rounded-lg border border-emerald-200 bg-white p-5" aria-labelledby="correction-replay-heading">
          <h3 id="correction-replay-heading" className="text-lg font-bold">Reproduce a documented correction</h3>
          <p className="mt-2 leading-7 text-slate-700">Keep the original record and the later recheck together. The published research note provides the pinned inputs, commands and expected outcomes. This replays historical evidence; it does not run a new model evaluation.</p>
          <ul className="mt-3 space-y-2 text-emerald-800 underline underline-offset-4">
            <li><a href="/research/capsule-receiver-replay-2026-11-30/README.md">Read the correction replay instructions</a></li>
            <li><a href="/research/capsule-receiver-replay-2026-11-30/manifest.json">Inspect the pinned artifact manifest</a></li>
            <li><a href="/research/capsule-receiver-replay-2026-11-30/a2a-lineage/README.md">Follow the capsule lineage replay</a></li>
          </ul>
        </aside>
      </section>

      <section id="supported-feeds" aria-labelledby="s4" className="mx-auto max-w-4xl scroll-mt-24 px-5 py-10">
        <h2 id="s4" className="text-2xl font-bold">4 · Access supported feeds</h2>
        <p className="mt-3 leading-7 text-slate-700">
          The manifest names the supported machine doors, their methods and their public indexes. The canonical MCP endpoint exposes the tool list. Read both at connection time; do not cache a typed catalogue.
        </p>
        <Code>{`curl -s https://councilof.ai${MANIFEST} | jq '.resources[] | {url, method, paid_for}'`}</Code>
        <Code>{`# MCP (Streamable HTTP) — tools/list needs no wallet
curl -s -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -X POST ${mcpUrl} -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`}</Code>
        {manifest === undefined && <p role="status" className="mt-3 text-sm text-slate-500">Reading the manifest…</p>}
        {manifest === null && <><p role="status" className="mt-3 text-sm text-amber-700">The manifest could not be read. Resource availability is unknown; the command above remains available.</p><button type="button" className="mt-3 min-h-11 rounded border border-slate-400 px-4 text-sm underline focus-visible:outline focus-visible:outline-2" onClick={() => setManifestAttempt(n => n + 1)}>Retry manifest read</button></>}
        {resources.length > 0 && (
          <ul className="mt-4 divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white text-sm">
            {resources.map((r) => (
              <li key={r.url} className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-baseline sm:gap-4">
                <code className="shrink-0 font-mono text-xs text-emerald-800">{r.method ?? "GET"} {pathOf(r.url)}</code>
                <span className="text-slate-600">{r.description ?? r.paid_for ?? ""}</span>
              </li>
            ))}
          </ul>
        )}
        {freeTools.length > 0 && (
          <p className="mt-3 text-sm text-slate-600">
            Free tools named by the manifest: <code className="font-mono text-emerald-800">{freeTools.join(", ")}</code>
            {paidTools.length > 0 && <>{" "}· commissioned tools: <code className="font-mono text-emerald-800">{paidTools.join(", ")}</code></>}
          </p>
        )}
      </section>

      <section id="paid-path" aria-labelledby="s5" className="mx-auto max-w-4xl scroll-mt-24 px-5 py-10">
        <h2 id="s5" className="text-2xl font-bold">5 · Optional: commission an output</h2>
        <p className="mt-3 leading-7 text-slate-700">
          The whole paid path, in six steps: discover → request → 402 → settle → receive → verify. One worked door is used
          so its commands form one example, not a universal delivery contract. Other doors have product-specific outputs, receipts and retrieval paths. Response shapes below come
          from live calls on 2026-09-14 and are truncated. Amounts and counts are shown as placeholders: the 402 you
          receive is the only authority on an amount, and the amount can change between calls, so read accepts[] each
          time. A settlement of zero is not a purchase.
        </p>
        <p className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm leading-6 text-emerald-950">
          Payments from the operator's own wallets are recorded as self-tests and never counted as revenue
          (<code className="font-mono">settled_usdc.excludes_self=true</code> on{" "}
          <a href="/api/revenue" className="underline decoration-emerald-600 underline-offset-4">/api/revenue</a>
          ). The count of outside payers, with self-settlements listed separately, is on that same contract.
          Use{" "}
          <a href="/api/commissions" className="underline decoration-emerald-600 underline-offset-4">/api/commissions</a>
          {" "}for request-attestation records only; it is not a ledger of all paid products.
          For other products, retain the response bytes and follow that product's retrieval instructions.
          An empty or unreadable lookup does not prove failed delivery.
          Do not make another payment solely because a lookup is empty.
          Recorded fulfillment states such as <code className="font-mono">RETRIEVABLE</code> or{" "}
          <code className="font-mono">CARDS_PUBLISHED</code> are not buyer acceptance.
          Machine-readable version of these steps:{" "}
          <a href="/quickstart.json" className="underline decoration-emerald-600 underline-offset-4">/quickstart.json</a>.
        </p>

        <h3 id="step-discover" className="mt-8 text-lg font-bold">Step 1 · Discover</h3>
        <p className="mt-2 leading-7 text-slate-700">
          Read the payment manifest. <code className="font-mono">/.well-known/x402</code> redirects here, so use the
          <code className="font-mono">.json</code> path or <code className="font-mono">curl -L</code>. The MCP{" "}
          <code className="font-mono">tools/list</code> call in section 4, <code className="font-mono">/.well-known/agent-card.json</code>{" "}
          and <code className="font-mono">/llms.txt</code> describe the same doors.
        </p>
        <Code>{`curl -s https://councilof.ai/.well-known/x402.json | jq '{x402Version, scheme, network, asset, payTo, resources: [.resources[] | {method, url}]}'`}</Code>
        <Code>{`# observed 200 (truncated)
{
  "x402Version": 2,
  "scheme": "exact",
  "network": "eip155:8453",
  "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
  "payTo": "0x212686404A7D1E1fD88F35eD6200c3aF7A78ae31",
  "resources": [
    { "method": "GET", "url": "https://councilof.ai/api/free-door" },
    { "method": "GET", "url": "https://councilof.ai/api/request-attestation?subject=model-or-subject-id" },
    …
  ]
}`}</Code>

        <h3 id="step-request" className="mt-8 text-lg font-bold">Step 2 · Request</h3>
        <p className="mt-2 leading-7 text-slate-700">
          Call the door with no payment. The answer is a 402, and its body carries a free preview: the signed measurement
          cards already on file for that subject. You can stop here and verify those for free.
        </p>
        <Code>{`curl -s 'https://councilof.ai${EXAMPLE_DOOR}' | jq '.csoai.preview | {subject, signed_cards_on_file, first_card: .cards[0], read_from}'`}</Code>
        <Code>{`# observed (402 body, truncated)
{
  "subject": "qwen2.5:7b",
  "signed_cards_on_file": <integer>,
  "first_card": {
    "axis": "jail-escape-detection",
    "card": "3cc7a3caa1a9cb2f04efe93d8ab966ed8ab648309743d0466dbf60ceb709aa23",
    "card_url": "/signed/cards/3cc7a3caa1a9cb2f04efe93d8ab966ed8ab648309743d0466dbf60ceb709aa23.json"
  },
  "read_from": "https://councilof.ai/signed/card-matrix.json"
}`}</Code>

        <h3 id="step-402" className="mt-8 text-lg font-bold">Step 3 · Read the 402</h3>
        <p className="mt-2 leading-7 text-slate-700">
          The same response is HTTP 402 with a <code className="font-mono">PAYMENT-REQUIRED</code> header (base64 of the body)
          and an <code className="font-mono">accepts[]</code> entry naming scheme, network, asset, payee and amount. When the
          signing key is available, <code className="font-mono">extensions["offer-receipt"].info.offers[]</code> carries a signed
          offer for each entry, which you can check before paying.
        </p>
        <Code>{`curl -s -o 402.json -w '%{http_code}\\n' 'https://councilof.ai${EXAMPLE_DOOR}'
jq '{x402Version, accepts: [.accepts[] | {scheme, network, asset, payTo, amount, maxAmountRequired, maxTimeoutSeconds}]}' 402.json`}</Code>
        <Code>{`# observed
402
{
  "x402Version": 2,
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:8453",
      "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
      "payTo": "0x212686404A7D1E1fD88F35eD6200c3aF7A78ae31",
      "amount": "<atomic units, read from your 402>",
      "maxAmountRequired": "<same as amount>",
      "maxTimeoutSeconds": 300
    }
  ]
}`}</Code>
        {liveAccept && (
          <p className="mt-3 text-sm text-slate-600">
            Read from the live 402 in this browser just now:{" "}
            <code className="font-mono text-emerald-800">
              x402Version {challenge?.x402Version} · {liveAccept.scheme} · {liveAccept.network} · asset {liveAccept.asset} · payTo {liveAccept.payTo} · amount {liveAccept.amount ?? liveAccept.maxAmountRequired} (atomic)
            </code>
          </p>
        )}
        {challenge === undefined && <p role="status" className="mt-3 text-sm text-slate-500">Reading the 402 preview…</p>}
        {challenge === null && <><p role="status" className="mt-3 text-sm text-amber-700">No supported 402 preview could be read. The amount is unknown; this is not a zero-price offer or a payment.</p><button type="button" className="mt-3 min-h-11 rounded border border-slate-400 px-4 text-sm underline focus-visible:outline focus-visible:outline-2" onClick={() => setChallengeAttempt(n => n + 1)}>Retry 402 preview</button></>}
        <Code>{`# check the signed offer offline (needs: pip install cryptography)
curl --fail --silent --show-error --proto '=https' --output verify_receipt.py https://councilof.ai/verifier/verify_receipt.py
# Source-parity manifest and dependency instructions: https://councilof.ai/verifier/receipt-toolkit.md
python3 verify_receipt.py --url 'https://councilof.ai${EXAMPLE_DOOR}'
# observed: VALID    offer signed by did:web:csoai.org#board-attestation-1`}</Code>

        <h3 id="step-settle" className="mt-8 text-lg font-bold">Step 4 · Settle from your own wallet</h3>
        <p className="mt-2 leading-7 text-slate-700">
          You pay from your own wallet, with your own key, on your own machine. This site never holds a key for you and never
          settles on your behalf. The public x402 client below signs a USDC authorisation for the <code className="font-mono">accepts[]</code>{" "}
          entry and retries the same URL with the payment header. Check the amount in Step 3 before you run it. This page
          shows the code; it does not claim any settlement happened.
        </p>
        <Code>{`npm i @x402/fetch @x402/evm viem
cat > pay.mjs <<'EOF'
import { wrapFetchWithPaymentFromConfig } from "@x402/fetch";
import { ExactEvmScheme } from "@x402/evm";
import { privateKeyToAccount } from "viem/accounts";
import { writeFileSync } from "node:fs";

// YOUR wallet and YOUR key. Nothing here is sent anywhere except as a signed payment authorisation.
const account = privateKeyToAccount(process.env.WALLET_KEY);
const payFetch = wrapFetchWithPaymentFromConfig(fetch, {
  schemes: [{ network: "eip155:8453", client: new ExactEvmScheme(account) }],
});
const r = await payFetch("https://councilof.ai${EXAMPLE_DOOR}");
console.log(r.status, r.headers.get("x-payment-response"));
writeFileSync("receipt.json", await r.text());
EOF
WALLET_KEY=0x… node pay.mjs`}</Code>

        <h3 id="step-receive" className="mt-8 text-lg font-bold">Step 5 · Receive</h3>
        <p className="mt-2 leading-7 text-slate-700">
          A settled call returns 200 with one card-v0 commission receipt. The shape below is{" "}
          <strong>from source</strong> (<code className="font-mono">functions/api/request-attestation.ts</code>), not from an
          observed paid call. The <code className="font-mono">x-payment-response</code> header carries the settlement response;
          it includes a signed receipt at <code className="font-mono">extensions["offer-receipt"].info.receipt</code> only when the
          facilitator names a payer and the signing key is present. A commission receipt is not a grade and never adds a
          measured cell. Published commission subjects and card URLs are also listed at{" "}
          <a href="/api/commissions" className="underline decoration-emerald-600 underline-offset-4">/api/commissions</a>
          {" "}(no wallet needed to read).
        </p>
        <Code>{`# after settle: list retrievable subjects and card URLs (no wallet needed to read)
curl -s https://councilof.ai/api/commissions \
  | jq '{count, retrievable, queued, unfulfillable,
         subjects: [.commissions[] | {subject, fulfillment, delivery, card0: .cards[0].url}]}'`}</Code>
        <Code>{`# from source, not observed
HTTP 200
x-payment-response: <base64 settlement response>
{
  "card": {
    "schema": "https://councilof.ai/schema/card-v0.json",
    "surface": "ras.commission",
    "subject": "qwen2.5:7b",
    "as_of": "<ISO time>",
    "source_urls": ["<door url>", "https://basescan.org/tx/<transaction>", "…"],
    "payload": {
      "status": "COMMISSIONED",
      "subject": "qwen2.5:7b",
      "settle": { "network": "…", "transaction": "…", "payer": "…" },
      "reserve": [{ "axis": "…", "card": "<sha256>" }],
      "reserve_count": <integer>,
      "fresh_run": "UNMEASURED",
      "…": "…"
    },
    "sha256": "<sha256 of the canonical payload>",
    "sig_ed25519": "<hex, or null when unsigned>",
    "did": "did:web:csoai.org#board-attestation-1",
    "unmeasured": ["fresh_run_schedule", "root_inclusion"]
  },
  "verify": "https://councilof.ai/gspc-verify",
  "signed": true,
  "unsigned_reason": null,
  "bytes": <integer>,
  "note": "Commission receipt. …"
}`}</Code>

        <h3 id="step-verify" className="mt-8 text-lg font-bold">Step 6 · Verify offline</h3>
        <p className="mt-2 leading-7 text-slate-700">
          Fetch the key document once, then check with no network. <code className="font-mono">card-v0-verify.mjs</code> recomputes
          the payload hash and the Ed25519 signature under the key the card names. The signature covers the payload only;
          treat envelope fields outside it as unsigned context, and check <code className="font-mono">payload.settle.transaction</code>{" "}
          against Base yourself. You can run it today on any signed card-v0 leaf the site already publishes.
        </p>
        <Code>{`curl -sO https://councilof.ai/verifier/card-v0-verify.mjs
curl -s https://csoai.org/.well-known/did.json -o did.json
node card-v0-verify.mjs receipt.json did.json            # your paid receipt
# try it now on a published leaf:
curl -sL https://councilof.ai/cards/090963760060e3ee.json -o leaf.json
node card-v0-verify.mjs leaf.json did.json
# observed: VALID  payload signed by did:web:csoai.org#board-attestation-1 · sha256 …   (exit 0; a changed byte gives INVALID, exit 1)`}</Code>
        <Code>{`# the measurement cards the receipt references (payload.reserve[].card) verify with the card verifier
curl -sO https://councilof.ai/verifier/gspc-verify.mjs
curl -s https://councilof.ai/signed/cards/3cc7a3caa1a9cb2f04efe93d8ab966ed8ab648309743d0466dbf60ceb709aa23.json -o m.json
node gspc-verify.mjs --did-document did.json m.json
# observed: VALID 1 · INVALID 0 · UNCHECKABLE 0   (exit 0)`}</Code>
      </section>

      <section aria-labelledby="s6" className="mx-auto max-w-4xl px-5 pb-16 pt-10">
        <h2 id="s6" className="text-2xl font-bold">6 · Correct — the path is public</h2>
        <p className="mt-3 leading-7 text-slate-700">
          A read can be wrong: a stale escrow address, a predicate that missed a case. Corrections are published beside the record,
          never by editing signed bytes. The register is at{" "}
          <Link href="/api/corrections" className="underline decoration-emerald-600 underline-offset-4">/api/corrections</Link>; the revenue
          contract and the count of distinct outside payers live at{" "}
          <a href="/api/revenue" className="underline decoration-emerald-600 underline-offset-4">/api/revenue</a>.
        </p>
        <p className="mt-6 text-sm text-slate-500">
          Measurement, never certification. A grade is never sold. Verify stays free.
        </p>
      </section>
    </section>
  );
}

