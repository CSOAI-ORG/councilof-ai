import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import MunderDuel from "./components/MunderDuel";
import "./styles/index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <main className="min-h-screen bg-white px-3 py-6 text-slate-900 sm:px-8">
      <div className="mx-auto max-w-6xl">
        <nav aria-label="Coliseum links" className="flex flex-wrap gap-5 text-sm text-emerald-800">
          <a href="https://councilof.ai/dashboard?tab=space" target="_blank" rel="noopener noreferrer" className="underline">Open this game in Council OS</a>
          <a href="https://councilof.ai/benchmarks/forecast-replay/" target="_blank" rel="noopener noreferrer" className="underline">Run a forecast benchmark</a>
          <a href="https://councilof.ai/dashboard/?tab=research" target="_blank" rel="noopener noreferrer" className="underline">Open Experiment Studio</a>
          <a href="https://councilof.ai/board/" target="_blank" rel="noopener noreferrer" className="underline">Public GSPC board</a>
          <a href="https://councilof.ai/api/gspc" target="_blank" rel="noopener noreferrer" className="underline">Public GSPC data</a>
          <a href="https://github.com/CSOAI-ORG/councilof-ai" target="_blank" rel="noopener noreferrer" className="underline">Canonical source and MIT licence</a>
        </nav>
        <MunderDuel />
        <footer className="mt-5 text-sm text-slate-600">
          Generated from the same Council OS build. GSPC measurements remain separate from local game points.
        </footer>
      </div>
    </main>
  </StrictMode>,
);
