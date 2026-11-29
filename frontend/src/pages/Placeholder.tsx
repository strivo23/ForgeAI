import { Construction } from "lucide-react";

interface PlaceholderProps {
  title: string;
  description?: string;
}

export default function Placeholder({ title, description }: PlaceholderProps) {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-xl font-semibold tracking-tight text-ink">{title}</h1>
      <p className="mt-0.5 text-sm text-muted">
        {description ?? "This module is part of a later development phase."}
      </p>
      <div className="mt-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-line bg-surface px-6 py-16 text-center">
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-bg text-muted">
          <Construction size={20} />
        </div>
        <p className="text-sm font-medium text-ink">Coming in an upcoming phase</p>
        <p className="mt-1 max-w-md text-xs text-muted">
          This page will be built in a later phase of the ForgeAI roadmap. Check
          back after the phase is approved.
        </p>
      </div>
    </div>
  );
}
