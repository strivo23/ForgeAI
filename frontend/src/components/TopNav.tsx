import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { Cpu } from "lucide-react";
import { getOllamaStatus } from "../lib/api";
import type { OllamaStatusResponse } from "../types";

const PAGE_TITLES: Record<string, string> = {
  "/": "Overview",
  "/create": "Create Agent",
  "/knowledge": "Knowledge Base",
  "/agents": "Agent Library",
  "/evaluations": "Evaluations",
  "/optimization": "Optimization",
  "/reports": "Reports",
  "/settings": "Settings",
};

function OllamaBadge({ status }: { status: OllamaStatusResponse | null }) {
  if (!status) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-muted">
        <span className="h-1.5 w-1.5 rounded-full bg-muted" />
        Ollama: checking
      </span>
    );
  }
  const ok = status.available && status.model_installed;
  return (
    <span
      className={[
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium",
        ok
          ? "border-primary/20 bg-primary/10 text-primary"
          : "border-amber-200 bg-amber-50 text-amber-700",
      ].join(" ")}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-primary" : "bg-amber-500"}`}
      />
      {ok ? "Ollama connected" : "Ollama issue"}
      <Cpu size={12} className="ml-0.5" />
    </span>
  );
}

export default function TopNav() {
  const location = useLocation();
  const title = location.pathname.endsWith("/chat")
    ? "Agent Chat"
    : PAGE_TITLES[location.pathname] ?? "ForgeAI";
  const [ollama, setOllama] = useState<OllamaStatusResponse | null>(null);

  useEffect(() => {
    let active = true;
    getOllamaStatus()
      .then((s) => {
        if (active) setOllama(s);
      })
      .catch(() => {
        if (active) setOllama({ available: false, base_url: "", configured_model: "", model_installed: false });
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <header className="flex h-14 items-center justify-between border-b border-line bg-surface px-6">
      <div className="flex items-center gap-2 text-sm">
        <span className="text-muted">ForgeAI</span>
        <span className="text-muted">/</span>
        <span className="font-medium text-ink">{title}</span>
      </div>

      <div className="flex items-center gap-2 sm:gap-4">
        <OllamaBadge status={ollama} />
        {ollama?.model_installed && (
          <span className="hidden lg:inline text-xs text-muted">
            model:{" "}
            <span className="font-medium text-ink">{ollama.configured_model}</span>
          </span>
        )}

        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
          FA
        </div>
      </div>
    </header>
  );
}
