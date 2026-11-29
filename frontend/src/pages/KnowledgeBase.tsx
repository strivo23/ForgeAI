import { useEffect, useRef, useState } from "react";
import {
  Database,
  Plus,
  Upload,
  FileText,
  Trash2,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Clock,
  Search,
  RefreshCw,
} from "lucide-react";
import {
  createKnowledgeBase,
  deleteDocument,
  deleteKnowledgeBase,
  listDocuments,
  listKnowledgeBases,
  uploadDocument,
  reindexDocument,
  searchKnowledgeBase,
  type SearchChunk,
} from "../lib/api";
import type { DocumentItem, KnowledgeBase } from "../types";

const STATUS_STYLES: Record<
  string,
  { label: string; icon: React.ElementType; className: string }
> = {
  indexed: {
    label: "Indexed",
    icon: CheckCircle2,
    className: "text-primary",
  },
  failed: {
    label: "Failed",
    icon: AlertCircle,
    className: "text-red-600",
  },
  pending: {
    label: "Pending",
    icon: Clock,
    className: "text-muted",
  },
  processing: {
    label: "Processing",
    icon: Loader2,
    className: "text-amber-600",
  },
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_STYLES[status] ?? {
    label: status,
    icon: Clock,
    className: "text-muted",
  };
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs font-medium capitalize ${cfg.className}`}
    >
      <Icon size={13} className={status === "processing" ? "animate-spin" : ""} />
      {cfg.label}
    </span>
  );
}

export default function KnowledgeBasePage() {
  const [bases, setBases] = useState<KnowledgeBase[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchChunk[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const refreshBases = async () => {
    try {
      const list = await listKnowledgeBases();
      setBases(list);
      if (list.length > 0 && !selectedId) setSelectedId(list[0].id);
    } catch (e) {
      setError("Could not load knowledge bases.");
    }
  };

  const refreshDocs = async (kbId: string) => {
    try {
      const list = await listDocuments(kbId);
      setDocs(list);
    } catch {
      setDocs([]);
    }
  };

  useEffect(() => {
    refreshBases();
  }, []);

  useEffect(() => {
    if (selectedId) refreshDocs(selectedId);
  }, [selectedId]);

  const selected = bases.find((b) => b.id === selectedId) ?? null;

  const handleCreate = async () => {
    const name = newName.trim();
    if (!name) return;
    setCreating(true);
    setError(null);
    try {
      const kb = await createKnowledgeBase(name);
      setBases((prev) => [kb, ...prev]);
      setSelectedId(kb.id);
      setNewName("");
    } catch {
      setError("Could not create the knowledge base.");
    } finally {
      setCreating(false);
    }
  };

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || !selectedId) return;
    setUploading(true);
    setError(null);
    try {
      for (const file of Array.from(fileList)) {
        await uploadDocument(file, selectedId);
      }
      await refreshDocs(selectedId);
      await refreshBases();
    } catch (e: unknown) {
      const msg =
        e instanceof Error ? e.message : "Upload failed.";
      setError(msg);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteDoc = async (id: string) => {
    if (!selectedId) return;
    await deleteDocument(id);
    await refreshDocs(selectedId);
    await refreshBases();
  };

  const handleDeleteKb = async (id: string) => {
    if (!window.confirm("Delete this knowledge base and all its documents?")) return;
    await deleteKnowledgeBase(id);
    setBases((prev) => prev.filter((b) => b.id !== id));
    if (selectedId === id) setSelectedId(null);
  };

  const handleSearch = async () => {
    if (!selectedId || !query.trim()) return;
    setSearching(true); setError(null);
    try { setSearchResults(await searchKnowledgeBase(selectedId, query.trim())); }
    catch { setError("Knowledge search failed. Check that documents are indexed."); }
    finally { setSearching(false); }
  };

  const handleReindex = async (id: string) => {
    if (!selectedId) return;
    setError(null);
    try { await reindexDocument(id); await refreshDocs(selectedId); }
    catch { setError("Document re-indexing failed."); }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">
          Knowledge Base
        </h1>
        <p className="mt-0.5 text-sm text-muted">
          Upload PDF, CSV, TXT and DOCX documents. Each is chunked, embedded
          locally, and indexed with FAISS.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[300px_1fr]">
        {/* Left: knowledge bases list */}
        <div className="space-y-4">
          <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
            <h3 className="mb-3 text-sm font-semibold text-ink">
              New Knowledge Base
            </h3>
            <div className="flex gap-2">
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleCreate()}
                placeholder="Name…"
                className="min-w-0 flex-1 rounded-md border border-line bg-bg px-3 py-1.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary/40"
              />
              <button
                type="button"
                onClick={handleCreate}
                disabled={creating || !newName.trim()}
                className="inline-flex items-center gap-1 rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-primary-hover disabled:opacity-50"
              >
                <Plus size={15} />
                Add
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-line bg-surface shadow-card">
            <div className="border-b border-line px-4 py-3">
              <h3 className="text-sm font-semibold text-ink">Bases</h3>
            </div>
            <ul className="divide-y divide-line">
              {bases.length === 0 && (
                <li className="px-4 py-6 text-center text-sm text-muted">
                  No knowledge bases yet.
                </li>
              )}
              {bases.map((kb) => (
                <li
                  key={kb.id}
                  className={`group flex cursor-pointer items-center justify-between px-4 py-3 transition-colors ${
                    selectedId === kb.id
                      ? "bg-primary/5"
                      : "hover:bg-ink/[0.03]"
                  }`}
                  onClick={() => setSelectedId(kb.id)}
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">
                      {kb.name}
                    </p>
                    <p className="text-[11px] text-muted">
                      {kb.document_count}{" "}
                      {kb.document_count === 1 ? "document" : "documents"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteKb(kb.id);
                    }}
                    className="rounded p-1 text-muted opacity-0 transition-opacity hover:bg-red-50 hover:text-red-600 group-hover:opacity-100"
                    aria-label="Delete knowledge base"
                  >
                    <Trash2 size={14} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Right: selected base detail + upload + documents */}
        <div className="space-y-4">
          {!selected ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-line bg-surface px-6 py-16 text-center">
              <Database size={28} className="mb-3 text-muted" />
              <p className="text-sm font-medium text-ink">
                Select a knowledge base
              </p>
              <p className="mt-1 max-w-sm text-xs text-muted">
                Create one on the left to start uploading documents.
              </p>
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between rounded-xl border border-line bg-surface p-4 shadow-card">
                <div>
                  <h2 className="text-base font-semibold text-ink">
                    {selected.name}
                  </h2>
                  <p className="text-xs text-muted">
                    {selected.document_count}{" "}
                    {selected.document_count === 1
                      ? "document"
                      : "documents"}{" "}
                    · created{" "}
                    {new Date(selected.created_at).toLocaleDateString()}
                  </p>
                </div>
              </div>

              {/* Upload zone */}
              <div className="rounded-xl border border-dashed border-line bg-surface p-6 shadow-card">
                <div className="flex flex-col items-center justify-center text-center">
                  <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-bg text-muted">
                    <Upload size={20} />
                  </div>
                  <p className="text-sm font-medium text-ink">
                    Upload documents to this knowledge base
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    PDF, CSV, TXT or DOCX · max {25} MB each
                  </p>
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                    className="mt-4 inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-primary-hover disabled:opacity-50"
                  >
                    {uploading ? (
                      <>
                        <Loader2 size={15} className="animate-spin" />
                        Uploading…
                      </>
                    ) : (
                      <>
                        <Upload size={15} />
                        Choose files
                      </>
                    )}
                  </button>
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".pdf,.csv,.txt,.docx"
                    className="hidden"
                    onChange={(e) => handleFiles(e.target.files)}
                  />
                </div>
              </div>

              {/* Documents list */}
              <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
                <h3 className="mb-2 text-sm font-semibold text-ink">Search this knowledge base</h3>
                <div className="flex gap-2"><input value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>e.key==="Enter"&&void handleSearch()} placeholder="Ask a question or enter keywords" className="min-w-0 flex-1 rounded-md border border-line px-3 py-2 text-sm"/><button disabled={searching||!query.trim()} onClick={()=>void handleSearch()} className="inline-flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm disabled:opacity-50"><Search size={14}/>{searching?"Searching…":"Search"}</button></div>
                {searchResults.length>0&&<div className="mt-3 space-y-2">{searchResults.map(c=><article key={c.id} className="rounded border border-line p-3"><p className="text-xs font-medium">{c.document_name} · chunk {c.chunk_index} · similarity {c.score==null?"—":c.score.toFixed(3)}</p><p className="mt-1 whitespace-pre-wrap text-xs text-muted">{c.text}</p></article>)}</div>}
                {query&&searchResults.length===0&&!searching&&<p className="mt-2 text-xs text-muted">No search results to display.</p>}
              </div>
              <div className="rounded-xl border border-line bg-surface shadow-card">
                <div className="border-b border-line px-4 py-3">
                  <h3 className="text-sm font-semibold text-ink">Documents</h3>
                </div>
                {docs.length === 0 ? (
                  <div className="px-4 py-10 text-center text-sm text-muted">
                    No documents in this knowledge base yet.
                  </div>
                ) : (
                  <ul className="divide-y divide-line">
                    {docs.map((doc) => (
                      <li
                        key={doc.id}
                        className="flex items-center justify-between px-4 py-3"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-bg text-muted">
                            <FileText size={15} />
                          </div>
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium text-ink">
                              {doc.filename}
                            </p>
                            <p className="text-[11px] text-muted">
                              {doc.file_type.toUpperCase()} ·{" "}
                              {formatBytes(doc.file_size)} ·{" "}
                              {doc.chunk_count}{" "}
                              {doc.chunk_count === 1 ? "chunk" : "chunks"}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3">
                          <StatusBadge status={doc.status} />
                          <button
                            type="button"
                            onClick={() => handleDeleteDoc(doc.id)}
                            className="rounded p-1 text-muted hover:bg-red-50 hover:text-red-600"
                            aria-label="Delete document"
                          >
                            <Trash2 size={14} />
                          </button>
                          <button type="button" onClick={() => void handleReindex(doc.id)} disabled={doc.status === "processing"} className="rounded p-1 text-muted hover:text-primary disabled:opacity-50" aria-label={`Re-index ${doc.filename}`} title="Re-index"><RefreshCw size={14}/></button>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
