// A bare number in this withdrawn index cannot resolve an edition or a topic.
import { headFromGet } from "../../api/_head";

type Context = { request: Request; params: { id: string | string[] } };

export function onRequestGet({ params }: Context) {
  if (typeof params.id !== "string" || !/^(?:[1-9]|[1-4][0-9]|5[0-2])$/.test(params.id)) {
    return new Response("Article not found", { status: 404 });
  }
  const target = "/operational-charter/#charter-editions";
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Withdrawn charter article | Council of AI</title></head>
<body><main><h1>This charter index entry was withdrawn</h1><p>Article ${params.id} used numbering from the former website. The January Partnership Charter and the September operational charter each have their own numbering.</p><p><a href="${target}">Read the charter editions and choose your source</a></p></main></body></html>`;
  return new Response(html, { status: 410, headers: {
    "content-type": "text/html; charset=utf-8", "x-robots-tag": "noindex",
    "cache-control": "public, max-age=300",
  } });
}

export const onRequestHead = headFromGet(onRequestGet);
