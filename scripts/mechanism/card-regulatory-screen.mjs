// Reuse the Python verifier and its immutable charter profile across JS producers.
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const entry = fileURLToPath(new URL("../../packages/venturi-capsule/card_regulatory_screen.py", import.meta.url));

export function cardRegulatoryScreen() {
  return JSON.parse(execFileSync("python3", [entry], { encoding: "utf8", timeout: 15_000 }));
}
