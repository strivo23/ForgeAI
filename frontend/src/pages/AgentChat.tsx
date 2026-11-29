import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Loader2, Plus, Send, ShieldAlert } from "lucide-react";
import { chatWithAgent, getAgent, getConversation, listAgentConversations } from "../lib/api";
import type { AgentDetail, ConversationMessageItem, ConversationSummary } from "../types";

export default function AgentChat() {
  const { agentId = "" } = useParams();
  const [agent, setAgent] = useState<AgentDetail | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [messages, setMessages] = useState<ConversationMessageItem[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshConversations = async () => setConversations(await listAgentConversations(agentId));

  useEffect(() => {
    let active = true;
    Promise.all([getAgent(agentId), listAgentConversations(agentId)])
      .then(([detail, history]) => {
        if (!active) return;
        setAgent(detail);
        setConversations(history);
      })
      .catch(() => active && setError("Could not load this agent or its conversations."))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [agentId]);

  const openConversation = async (id: string) => {
    setError(null);
    try {
      const detail = await getConversation(id);
      setConversationId(detail.id);
      setMessages(detail.messages);
    } catch {
      setError("Could not load conversation history.");
    }
  };

  const sendMessage = async () => {
    const value = draft.trim();
    if (!value || sending) return;
    setSending(true);
    setError(null);
    setDraft("");
    try {
      const response = await chatWithAgent(agentId, value, conversationId);
      setConversationId(response.conversation_id);
      const detail = await getConversation(response.conversation_id);
      setMessages(detail.messages);
      await refreshConversations();
    } catch (e) {
      setDraft(value);
      setError(e instanceof Error ? e.message : "The agent could not complete the message.");
    } finally {
      setSending(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void sendMessage();
  };

  if (loading) return <div className="flex items-center justify-center p-16 text-sm text-muted"><Loader2 size={17} className="mr-2 animate-spin" /> Loading agent…</div>;
  if (!agent) return <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error ?? "Agent not found."}</div>;

  return (
    <div className="mx-auto flex h-full max-w-7xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/agents" className="rounded-md border border-line p-2 text-muted hover:text-ink" aria-label="Back to agent library"><ArrowLeft size={16} /></Link>
          <div>
            <h1 className="text-lg font-semibold text-ink">{agent.name}</h1>
            <p className="text-xs text-muted">Version {agent.current_version} · generic agent runtime</p>
          </div>
        </div>
        <button type="button" onClick={() => { setConversationId(undefined); setMessages([]); }} className="inline-flex items-center gap-1.5 rounded-md border border-line px-3 py-2 text-sm text-ink hover:bg-ink/[0.03]"><Plus size={15} /> New conversation</button>
      </div>

      {error && <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 lg:grid-cols-[250px_1fr]">
        <aside className="max-h-44 overflow-y-auto rounded-xl border border-line bg-surface p-3 lg:max-h-none">
          <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">Conversation history</h2>
          {conversations.length === 0 ? <p className="py-4 text-xs text-muted">No conversations yet.</p> : (
            <ul className="space-y-1">
              {conversations.map((item) => (
                <li key={item.id}>
                  <button type="button" onClick={() => void openConversation(item.id)} className={`w-full rounded-md px-2.5 py-2 text-left text-xs ${conversationId === item.id ? "bg-primary/10 text-primary" : "text-ink hover:bg-ink/[0.04]"}`}>
                    <span className="block truncate font-medium">{item.title}</span>
                    <span className="mt-1 block text-[10px] text-muted">{new Date(item.updated_at).toLocaleString()}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section className="flex min-h-[55vh] min-w-0 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-card lg:min-h-0">
          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 && <div className="py-14 text-center"><p className="text-sm font-medium text-ink">Start a conversation</p><p className="mt-1 text-xs text-muted">Answers follow this agent’s scope, evidence and refusal policies.</p></div>}
            {messages.filter((item) => item.role !== "tool").map((item) => (
              <article key={item.id} className={`max-w-3xl rounded-xl px-4 py-3 ${item.role === "user" ? "ml-auto bg-primary text-white" : "bg-bg text-ink"}`}>
                {item.refused && <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-amber-700"><ShieldAlert size={14} aria-hidden="true" /> Outside the agent’s scope or available evidence</div>}
                <p className="whitespace-pre-wrap text-sm leading-relaxed">{item.content}</p>
                {item.citations?.length > 0 && (
                  <div className="mt-3 space-y-2 border-t border-line/70 pt-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-muted">Sources</p>
                    {item.citations.map((citation) => (
                      <details key={citation.chunk_id} className="rounded-md border border-line bg-white/70 p-2 text-xs">
                        <summary className="cursor-pointer font-medium text-primary">[{citation.source_ref}] {citation.document} · chunk {citation.chunk_index}</summary>
                        <p className="mt-2 whitespace-pre-wrap text-ink/80">{citation.excerpt}</p>
                      </details>
                    ))}
                  </div>
                )}
                {Array.isArray(item.metadata_json.tool_calls) && item.metadata_json.tool_calls.length > 0 && (
                  <details className="mt-3 border-t border-line/70 pt-2 text-xs">
                    <summary className="cursor-pointer font-medium text-muted">Tool activity ({item.metadata_json.tool_calls.length})</summary>
                    <pre className="mt-2 overflow-x-auto rounded bg-white/70 p-2 text-[10px]">{JSON.stringify(item.metadata_json.tool_calls, null, 2)}</pre>
                  </details>
                )}
              </article>
            ))}
            {sending && <div className="flex items-center gap-2 text-xs text-muted"><Loader2 size={14} className="animate-spin" /> Agent is checking evidence and permitted tools…</div>}
          </div>
          <form onSubmit={submit} className="flex items-end gap-2 border-t border-line p-3">
            <textarea value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void sendMessage(); } }} maxLength={12000} rows={2} placeholder="Ask this agent…" className="min-w-0 flex-1 resize-y rounded-md border border-line bg-bg px-3 py-2 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary/40" />
            <button type="submit" disabled={sending || !draft.trim()} className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-50"><Send size={15} /> Send</button>
          </form>
        </section>
      </div>
    </div>
  );
}
