// Reuse the Python verifier and its immutable charter profile across JS producers.
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const entry = fileURLToPath(new URL("../../packages/venturi-capsule/card_regulatory_screen.py", import.meta.url));

export function cardRegulatoryScreen(acquire = false) {
  const args = acquire ? [entry, "--new-artifact"] : [entry];
  return JSON.parse(execFileSync("python3", args, { encoding: "utf8", timeout: acquire ? 260_000 : 15_000, maxBuffer: 4 * 1024 * 1024 }));
}
