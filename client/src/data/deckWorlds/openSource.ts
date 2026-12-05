import type { Slide } from "@/components/scrollworld";

// /open-source: source-linked instruments, tools and reuse boundaries.
// Keep study outcomes in their signed per-check artifacts and participation in its dated register.

export const OPEN_SOURCE_HERO = {
  "kicker": "Open code and evidence",
  "title": "Open code. Reproducible checks. Verifiable records.",
  "lede": "Explore Council's measurement instruments, software, datasets and research. Start with a free check, inspect the source and keep each artifact's revision, licence and measured limits with it.",
  "bg": {
    "src": "/images/coliseum_swarm_clash.jpg",
    "alt": "Components assembled into a shared measurement workflow"
  },
  "actions": [
    {
      "href": "/connect/",
      "label": "Connect the free tools",
      "primary": true
    },
    {
      "href": "/methodology/",
      "label": "Read the method"
    }
  ]
};

export const OPEN_SOURCE_SLIDES: Slide[] = [
  {
    "kicker": "Published methods",
    "title": "Start with a check you can inspect",
    "body": "Follow a GSPC result to its declared test bank, grading rules, sample and observation date. Read the published instrument before adapting it to a different question. A reproduction needs the same inputs and method revision; a new result needs its own evidence.",
    "points": [
      {
        "tag": "benefit",
        "text": "Inspect the test and grading rules behind a result"
      },
      {
        "tag": "benefit",
        "text": "Keep exact source revisions and input bytes"
      },
      {
        "tag": "benefit",
        "text": "Read measured, tied and untested comparisons separately"
      }
    ],
    "href": "/methodology/",
    "cta": "Inspect the measurement method",
    "video": {
      "src": "/videos/csoai-architecture.mp4",
      "poster": "/videos/csoai-architecture.jpg",
      "title": "Council of AI architecture overview"
    }
  },
  {
    "kicker": "Tools in your workflow",
    "title": "Read Council evidence from your AI client",
    "body": "The public MCP tools expose published measurements and corrections to supported AI clients. Choose a platform guide, make a free evidence read and inspect the returned date and scope. A setup guide is a starting point; a successful call from your own client is a separate integration check.",
    "points": [
      {
        "tag": "benefit",
        "text": "Use the published free MCP connection route"
      },
      {
        "tag": "benefit",
        "text": "Keep observation dates beside the values you reuse"
      },
      {
        "tag": "benefit",
        "text": "Check service scope and terms before any paid request"
      }
    ],
    "href": "/connect/",
    "cta": "Choose your AI platform",
    "bg": {
      "src": "/images/secure_evidence_vault.jpg",
      "alt": "Evidence records accessible through a common tool connection"
    }
  },
  {
    "kicker": "Models and disclosures",
    "title": "See what was tested, and what an overlay changes",
    "body": "Browse the measured-model catalogue to inspect tested subjects, base models and disclosed prompt overlays. A prompt overlay does not by itself establish newly trained model weights. Keep ownership labels, model licences, dataset rights and recorded measurements distinct when you build on this work.",
    "points": [
      {
        "tag": "benefit",
        "text": "Inspect model disclosures alongside recorded results"
      },
      {
        "tag": "benefit",
        "text": "Distinguish a base model, prompt overlay and research demonstration"
      },
      {
        "tag": "benefit",
        "text": "Check the applicable model and data licences"
      }
    ],
    "href": "/models-measured/",
    "cta": "Browse measured models"
  },
  {
    "kicker": "Free verification",
    "title": "Check the record against its published key",
    "body": "Open a supported signed record in the free verifier and inspect the exact bytes and key binding. Public keys are published through the Council's DID documents. Signature validity, root inclusion, measurement quality, signer identity and freshness answer different questions; keep each result visible.",
    "points": [
      {
        "tag": "benefit",
        "text": "Verify supported records without an account or fee"
      },
      {
        "tag": "benefit",
        "text": "Retain the digest, key and record revision"
      },
      {
        "tag": "benefit",
        "text": "Follow corrections and superseding evidence"
      }
    ],
    "href": "/gspc-verify/",
    "cta": "Verify a published record",
    "bg": {
      "src": "/images/verifiable_evidence_card.jpg",
      "alt": "A measurement record available for signature and integrity checks"
    }
  },
  {
    "kicker": "Signing and authority",
    "title": "Inspect how a record is produced",
    "body": "Signing and verification are different operations. Council publishes software and evidence profiles for inspecting records; the execution and key-management path depends on the specific service or local tool. The free verifier does not need a private signing key. A signature does not supply a person's consent or permission to execute an action.",
    "points": [
      {
        "tag": "benefit",
        "text": "Inspect the implementation and evidence profile"
      },
      {
        "tag": "benefit",
        "text": "Separate record integrity from execution authority"
      },
      {
        "tag": "benefit",
        "text": "Keep human review and observed effects in their own records"
      }
    ],
    "href": "/trust-center/",
    "cta": "Inspect the implementation references"
  },
  {
    "kicker": "Content provenance",
    "title": "Test the file your audience receives",
    "body": "The signed Article 50 evidence pack reports separate checks for its recorded assets and transforms. C2PA is the format studied there; the pack does not establish an exclusive way to meet legal duties. Inspect manifest detection, asset binding, signature and issuer checks separately, then compare an authorised original with its delivered output.",
    "points": [
      {
        "tag": "benefit",
        "text": "Read the per-check evidence and recorded coverage"
      },
      {
        "tag": "benefit",
        "text": "Try the free unsigned marking preview"
      },
      {
        "tag": "benefit",
        "text": "Keep the input digest and transformation history"
      }
    ],
    "href": "/packs/eu-article-50/",
    "cta": "Inspect content-marking evidence",
    "bg": {
      "src": "/images/liveness_drift_engine.jpg",
      "alt": "An asset passing through compression and re-encoding stages"
    }
  },
  {
    "kicker": "Research you can follow",
    "title": "Reproduce the observation before extending the claim",
    "body": "The versioned GSPC and MEOK research pack contains source-linked aggregate observations, methods and a white paper. Inspect the pinned release and its limitations before reusing a conclusion. A research demonstration, exact-byte mirror and independent reproduction are separate stages.",
    "points": [
      {
        "tag": "benefit",
        "text": "Pin the dataset revision and supporting method"
      },
      {
        "tag": "benefit",
        "text": "Separate research demonstrations from board measurements"
      },
      {
        "tag": "benefit",
        "text": "Retain mismatches and missing evidence for later review"
      }
    ],
    "href": "https://huggingface.co/datasets/csoai/gspc-meok-evidence-adaptation-lab/tree/a533a34ccb9f428d0fb3dd6b9f1f831c5f43d1c6",
    "cta": "Read the versioned research pack",
    "image": {
      "src": "/images/literacy_training_arena.jpg",
      "alt": "A research and learning environment for inspecting evidence"
    }
  },
  {
    "kicker": "From example to engagement",
    "title": "Bring a question and define the evidence",
    "body": "Start with the public examples. For a fresh measurement, evidence assembly or continuing claim maintenance, agree the subject, sources, method, deliverable, review capacity and acceptance criteria in writing. Council OS brings the existing evidence tools together; the service catalogue explains the available enquiry routes.",
    "points": [
      {
        "tag": "benefit",
        "text": "Explore free previews before discussing a scope"
      },
      {
        "tag": "benefit",
        "text": "Agree deliverables and review capacity before commissioning work"
      },
      {
        "tag": "benefit",
        "text": "Record recipient acceptance and the next recheck separately"
      }
    ],
    "href": "/services/",
    "cta": "Explore services and previews"
  }
];

export const OPEN_SOURCE_NOT_CLAIMED = [
  "Each study applies to its recorded instrument, assets, transforms and date. Read its per-check findings and coverage before generalising.",
  "The participation records page links the evidence for Council's memberships and standards activity. Participation does not establish endorsement, certification or adoption of a proposal.",
  "Registry downloads are distribution events. They do not establish unique people, active installations, customer acceptance or repeat paid use.",
  "Code, model weights, prompt overlays and datasets can have different licences and source-rights conditions. Check the exact artifact before reuse.",
  "Ed25519 signing does not establish post-quantum signing. Any post-quantum implementation needs its own published artifact and verification evidence.",
  "Verifying a record does not grant permission to execute a tool or act on someone else's data."
];

export const OPEN_SOURCE_RELATED = [
  {
    "href": "https://github.com/CSOAI-ORG/councilof-ai",
    "label": "Read the source repository",
    "what": "Inspect the software, instruments and file-specific licence notices."
  },
  {
    "href": "/connect/",
    "label": "Connect your AI client",
    "what": "Choose a platform guide and try a free evidence read."
  },
  {
    "href": "/models-measured/",
    "label": "Models and overlays",
    "what": "Inspect tested subjects, ownership disclosures and recorded results."
  },
  {
    "href": "/gspc-verify/",
    "label": "Verify a record",
    "what": "Check supported record bytes and signatures for free."
  },
  {
    "href": "/memberships/",
    "label": "Participation records",
    "what": "Read the dated evidence for memberships and standards activity."
  },
  {
    "href": "/claim-maintenance/",
    "label": "Keep claims under review",
    "what": "Follow public sources, dated checks and corrections."
  }
];
