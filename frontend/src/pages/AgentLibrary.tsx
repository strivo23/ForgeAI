import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Archive, Bot, ChevronDown, ChevronUp, Loader2, MessageSquare, RefreshCw } from "lucide-react";
import { archiveAgent, getAgent, getAgentVersions, listAgents, updateAgent } from "../lib/api";
import type { Agent, AgentDetail, AgentVersionItem } from "../types";

export default function AgentLibrary() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selected, setSelected] = useState<AgentDetail | null>(null);
  const [versions, setVersions] = useState<AgentVersionItem[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editDescription, setEditDescription] = useState("");
  const [editObjective, setEditObjective] = useState("");
  const [editInstructions, setEditInstructions] = useState("");
  const [saving, setSaving] = useState(false);

  const refresh = async () => {
    setLoading(true);
    setError(null);
    try {
      setAgents(await listAgents());
    } catch {
      setError("Could not load agents from the ForgeAI API.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void refresh(); }, []);

  const showDetails = async (id: string) => {
    if (expanded === id) {
      setExpanded(null);
      setSelected(null);
      return;
    }
    setError(null);
    try {
      const [detail, history] = await Promise.all([getAgent(id), getAgentVersions(id)]);
      setSelected(detail);
      setEditDescription(detail.current_definition.description);
      setEditObjective(detail.current_definition.objective);
      setEditInstructions(detail.current_definition.system_instructions);
      setVersions(history);
      setExpanded(id);
    } catch {
      setError("Could not load this agent and its versions.");
    }
  };

  const saveDefinition = async () => {
    if (!selected) return;
    setSaving(true); setError(null);
    try {
      const updated = await updateAgent(selected.id, { description: editDescription, objective: editObjective, system_instructions: editInstructions });
      setSelected(updated); setAgents(current => current.map(item => item.id === updated.id ? updated : item));
      setVersions(await getAgentVersions(updated.id));
    } catch (e: any) { setError(e?.response?.data?.detail ?? "Could not save a new agent version."); }
    finally { setSaving(false); }
  };

  const handleArchive = async (agent: Agent) => {
    if (!window.confirm(`Archive ${agent.name}? Its versions and history will be preserved.`)) return;
    try {
      await archiveAgent(agent.id);
      setAgents((current) => current.filter((item) => item.id !== agent.id));
      if (expanded === agent.id) {
        setExpanded(null);
        setSelected(null);
      }
    } catch {
      setError("Could not archive this agent.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">Agent Library</h1>
          <p className="mt-0.5 text-sm text-muted">Versioned agent definitions generated from your requirements.</p>
        </div>
        <button type="button" onClick={() => void refresh()} className="inline-flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm text-ink hover:bg-ink/[0.03]">
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {loading ? (
        <div className="flex items-center justify-center gap-2 rounded-xl border border-line bg-surface p-12 text-sm text-muted"><Loader2 size={17} className="animate-spin" /> Loading agents…</div>
      ) : agents.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line bg-surface px-6 py-16 text-center">
          <Bot size={28} className="mx-auto mb-3 text-muted" />
          <p className="text-sm font-medium text-ink">No agents yet</p>
          <p className="mt-1 text-xs text-muted">Complete the Create Agent workflow to generate a versioned agent definition.</p>
          <Link to="/create" className="mt-4 inline-flex rounded-md bg-primary px-4 py-2 text-sm font-medium text-white">Create an agent</Link>
        </div>
      ) : (
        <div className="space-y-3">
          {agents.map((agent) => (
            <section key={agent.id} className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
              <div className="flex flex-wrap items-center justify-between gap-3 p-4">
                <button type="button" onClick={() => void showDetails(agent.id)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary"><Bot size={19} /></span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold text-ink">{agent.name}</span>
                    <span className="mt-0.5 block truncate text-xs text-muted">{agent.description}</span>
                    <span className="mt-1 block text-[11px] text-muted">Version {agent.current_version} · created {new Date(agent.created_at).toLocaleDateString()}</span>
                  </span>
                  {expanded === agent.id ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                <div className="flex items-center gap-2">
                  <Link to={`/agents/${agent.id}/chat`} className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-2 text-xs font-medium text-white hover:bg-primary-hover"><MessageSquare size={14} /> Chat</Link>
                  <button type="button" onClick={() => void handleArchive(agent)} className="inline-flex items-center gap-1.5 rounded-md border border-line px-3 py-2 text-xs text-muted hover:text-red-600" aria-label={`Archive ${agent.name}`}><Archive size={14} /> Archive</button>
                </div>
              </div>
              {expanded === agent.id && selected && (
                <div className="space-y-4 border-t border-line bg-bg/40 p-4">
                  <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                    <div className="space-y-2">
                      <h2 className="text-sm font-semibold text-ink">Edit configuration (saves a new version)</h2>
                      <label className="block text-xs text-muted">Description<input value={editDescription} onChange={e=>setEditDescription(e.target.value)} className="mt-1 w-full rounded border border-line bg-surface px-3 py-2 text-sm text-ink" /></label>
                      <label className="block text-xs text-muted">Objective<textarea value={editObjective} onChange={e=>setEditObjective(e.target.value)} rows={3} className="mt-1 w-full rounded border border-line bg-surface px-3 py-2 text-sm text-ink" /></label>
                      <label className="block text-xs text-muted">System instructions<textarea value={editInstructions} onChange={e=>setEditInstructions(e.target.value)} rows={7} className="mt-1 w-full rounded border border-line bg-surface px-3 py-2 text-sm text-ink" /></label>
                      <button type="button" disabled={saving || editInstructions.trim().length < 20} onClick={()=>void saveDefinition()} className="rounded bg-primary px-3 py-2 text-xs font-medium text-white disabled:opacity-50">{saving ? "Saving…" : "Save as new version"}</button>
                    </div>
                    <div>
                      <h2 className="mb-2 text-sm font-semibold text-ink">Current declarative definition</h2>
                      <pre className="max-h-96 overflow-auto rounded-md border border-line bg-surface p-3 text-xs">{JSON.stringify(selected.current_definition, null, 2)}</pre>
                    </div>
                    <div>
                      <h2 className="mb-2 text-sm font-semibold text-ink">Immutable version history</h2>
                      <div className="space-y-2">
                        {versions.map((version) => (
                          <details key={version.id} className="rounded-md border border-line bg-surface p-3">
                            <summary className="cursor-pointer text-sm font-medium text-ink">Version {version.version} · {new Date(version.created_at).toLocaleString()}</summary>
                            <p className="mt-2 text-xs text-muted">Source: {String(version.generation_metadata.source ?? version.generation_metadata.generator ?? "generated")}</p>
                            <pre className="mt-2 max-h-64 overflow-auto rounded bg-bg p-2 text-[11px]">{JSON.stringify(version.definition, null, 2)}</pre>
                          </details>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
