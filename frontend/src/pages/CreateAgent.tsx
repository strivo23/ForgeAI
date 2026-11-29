import { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowLeft,
  FileText,
  Sparkles,
  CheckCircle2,
  Loader2,
  AlertCircle,
  Database,
  ShieldCheck,
  XCircle,
  HelpCircle,
} from "lucide-react";
import {
  answerQuestions,
  createRequirement,
  generatePreview,
  generateQuestions,
  getKnowledgeBase,
  generateAgent,
  listKnowledgeBases,
  runGroundability,
  updateRequirementSpec,
} from "../lib/api";
import type {
  GroundabilityTopic,
  AgentDetail,
  KnowledgeBase,
  KnowledgeBaseDetail,
  RequirementDetail,
} from "../types";

const STEPS = [
  { id: 1, label: "Requirement", icon: Sparkles },
  { id: 2, label: "Documents", icon: FileText },
  { id: 3, label: "Intake", icon: HelpCircle },
  { id: 4, label: "Preview", icon: FileText },
  { id: 5, label: "Groundability", icon: ShieldCheck },
  { id: 6, label: "Agent", icon: Sparkles },
];

const GROUND_STYLES: Record<
  string,
  { label: string; icon: React.ElementType; className: string }
> = {
  supported: {
    label: "Supported",
    icon: CheckCircle2,
    className: "text-primary border-primary/20 bg-primary/5",
  },
  partially_supported: {
    label: "Partially supported",
    icon: AlertCircle,
    className: "text-amber-600 border-amber-200 bg-amber-50",
  },
  unsupported: {
    label: "Unsupported",
    icon: XCircle,
    className: "text-red-600 border-red-200 bg-red-50",
  },
  no_knowledge_base: {
    label: "No KB attached",
    icon: AlertCircle,
    className: "text-muted border-line bg-bg",
  },
  contradicted: {
    label: "Contradicted",
    icon: XCircle,
    className: "text-red-600 border-red-200 bg-red-50",
  },
  unassessed: {
    label: "Needs review",
    icon: AlertCircle,
    className: "text-amber-600 border-amber-200 bg-amber-50",
  },
};

function StepIndicator({ current }: { current: number }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {STEPS.map((step, idx) => {
        const Icon = step.icon;
        const done = current > step.id;
        const active = current === step.id;
        return (
          <div key={step.id} className="flex items-center gap-2">
            <div
              className={[
                "flex h-7 w-7 items-center justify-center rounded-full border text-xs font-semibold transition-colors",
                done
                  ? "border-primary bg-primary text-white"
                  : active
                  ? "border-primary bg-primary/10 text-primary"
                  : "border-line bg-surface text-muted",
              ].join(" ")}
            >
              {done ? <CheckCircle2 size={14} /> : <Icon size={14} />}
            </div>
            <span
              className={[
                "text-xs font-medium",
                active ? "text-ink" : done ? "text-ink/70" : "text-muted",
              ].join(" ")}
            >
              {step.label}
            </span>
            {idx < STEPS.length - 1 && (
              <div
                className={[
                  "h-px w-6",
                  done ? "bg-primary" : "bg-line",
                ].join(" ")}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

function Panel({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-line bg-surface p-5 shadow-card">
      <h3 className="mb-3 text-sm font-semibold text-ink">{title}</h3>
      {children}
    </div>
  );
}

function Loading({ label }: { label: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <Loader2 size={28} className="mb-3 animate-spin text-primary" />
      <p className="text-sm font-medium text-ink">{label}</p>
      <p className="mt-1 text-xs text-muted">
        This runs through your configured Ollama model and may take up to its request timeout. Keep this page open while it works.
      </p>
    </div>
  );
}

export default function CreateAgent() {
  const [step, setStep] = useState(1);
  const [bases, setBases] = useState<KnowledgeBase[]>([]);
  const [kbDetail, setKbDetail] = useState<KnowledgeBaseDetail | null>(null);

  // Step 1
  const [brief, setBrief] = useState("");
  const [selectedKbId, setSelectedKbId] = useState<string | null>(null);

  // Requirement + derived data
  const [req, setReq] = useState<RequirementDetail | null>(null);
  const [generatedAgent, setGeneratedAgent] = useState<AgentDetail | null>(null);
  const [allowWarnings, setAllowWarnings] = useState(false);
  const [topicsDraft, setTopicsDraft] = useState("");

  // Step 3 answers
  const [answers, setAnswers] = useState<Record<string, string>>({});

  // UI state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listKnowledgeBases().then(setBases).catch(() => setBases([]));
  }, []);

  useEffect(() => {
    if (selectedKbId) {
      getKnowledgeBase(selectedKbId)
        .then(setKbDetail)
        .catch(() => setKbDetail(null));
    } else {
      setKbDetail(null);
    }
  }, [selectedKbId]);

  const canProceed =
    (step === 1 && brief.trim().length > 0) ||
    (step === 3 && req && req.questions.length > 0) ||
    step === 2 ||
    step === 4 ||
    step === 5;

  const handleCreate = async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await createRequirement(brief.trim(), selectedKbId ?? undefined);
      setReq(r);
      setStep(2);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create requirement.");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateQuestions = async () => {
    if (!req) return;
    setLoading(true);
    setError(null);
    try {
      const r = await generateQuestions(req.id);
      setReq(r);
      setStep(3);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not generate questions."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitAnswers = async () => {
    if (!req) return;
    setLoading(true);
    setError(null);
    try {
      const payload = req.questions
        .map((q) => ({
          question_id: q.id,
          answer: answers[q.id] ?? "",
        }))
        .filter((a) => a.answer.trim().length > 0);
      const r = await answerQuestions(req.id, payload);
      setReq(r);
      const withPreview = await generatePreview(r.id);
      setReq(withPreview);
      setTopicsDraft(withPreview.spec?.must_answer_topics.join("\n") ?? "");
      setStep(4);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not build preview.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveTopics = async () => {
    if (!req?.spec) return;
    setLoading(true); setError(null);
    try {
      const updated = await updateRequirementSpec(req.id, { ...req.spec, must_answer_topics: topicsDraft.split(/\r?\n/).map(x=>x.trim()).filter(Boolean) });
      setReq(updated);
    } catch { setError("Could not save the reviewed specification."); }
    finally { setLoading(false); }
  };

  const handleGroundability = async () => {
    if (!req) return;
    setLoading(true);
    setError(null);
    try {
      const r = await runGroundability(req.id);
      setReq(r);
      setStep(5);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not run groundability analysis."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateAgent = async () => {
    if (!req) return;
    setLoading(true);
    setError(null);
    try {
      const agent = await generateAgent(req.id, allowWarnings);
      setGeneratedAgent(agent);
      setStep(6);
    } catch (e) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? (e instanceof Error ? e.message : "Could not generate the agent."));
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setStep(1);
    setReq(null);
    setGeneratedAgent(null);
    setAllowWarnings(false);
    setAnswers({});
    setBrief("");
    setSelectedKbId(null);
    setError(null);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">
          Create Agent
        </h1>
        <p className="mt-0.5 text-sm text-muted">
          Define a requirement, clarify it, and analyze whether your documents
          can support it.
        </p>
      </div>

      <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
        <StepIndicator current={step} />
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Step 1: Requirement */}
      {step === 1 && (
        <div className="space-y-4">
          <Panel title="1. Describe the agent you need">
            <textarea
              value={brief}
              onChange={(e) => setBrief(e.target.value)}
              placeholder="Write a one-paragraph description of the agent you need. For example: 'I need an assistant that answers employee questions about our leave and attendance policies...'"
              rows={5}
              className="w-full resize-none rounded-md border border-line bg-bg px-3 py-2.5 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary/40"
            />
          </Panel>

          <Panel title="2. Choose a knowledge base (optional)">
            {bases.length === 0 ? (
              <p className="text-sm text-muted">
                No knowledge bases yet.{" "}
                <a href="/knowledge" className="text-primary hover:underline">
                  Create one
                </a>{" "}
                to ground the agent in your documents.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <label
                  className={[
                    "flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2.5 text-sm transition-colors",
                    selectedKbId === null
                      ? "border-primary bg-primary/5"
                      : "border-line hover:border-ink/20",
                  ].join(" ")}
                >
                  <input
                    type="radio"
                    name="kb"
                    checked={selectedKbId === null}
                    onChange={() => setSelectedKbId(null)}
                    className="accent-primary"
                  />
                  <span className="text-ink">No knowledge base</span>
                </label>
                {bases.map((kb) => (
                  <label
                    key={kb.id}
                    className={[
                      "flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2.5 text-sm transition-colors",
                      selectedKbId === kb.id
                        ? "border-primary bg-primary/5"
                        : "border-line hover:border-ink/20",
                    ].join(" ")}
                  >
                    <input
                      type="radio"
                      name="kb"
                      checked={selectedKbId === kb.id}
                      onChange={() => setSelectedKbId(kb.id)}
                      className="accent-primary"
                    />
                    <div className="min-w-0">
                      <p className="truncate font-medium text-ink">{kb.name}</p>
                      <p className="text-[11px] text-muted">
                        {kb.document_count}{" "}
                        {kb.document_count === 1 ? "document" : "documents"}
                      </p>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </Panel>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleCreate}
              disabled={!brief.trim() || loading}
              className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-primary-hover disabled:opacity-50"
            >
              {loading ? (
                <Loader2 size={15} className="animate-spin" />
              ) : (
                <ArrowRight size={15} />
              )}
              Continue
            </button>
          </div>
        </div>
      )}

      {/* Step 2: Documents */}
      {step === 2 && req && (
        <div className="space-y-4">
          <Panel title="Attached knowledge base">
            {kbDetail ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Database size={16} className="text-primary" />
                  <span className="font-medium text-ink">{kbDetail.name}</span>
                  <span className="text-xs text-muted">
                    {kbDetail.document_count} documents
                  </span>
                </div>
                <ul className="divide-y divide-line rounded-md border border-line">
                  {kbDetail.documents.map((d) => (
                    <li
                      key={d.id}
                      className="flex items-center justify-between px-3 py-2 text-sm"
                    >
                      <div className="flex items-center gap-2">
                        <FileText size={14} className="text-muted" />
                        <span className="text-ink">{d.filename}</span>
                      </div>
                      <span className="text-xs text-muted">
                        {d.file_type.toUpperCase()} · {d.chunk_count} chunks ·{" "}
                        {d.status}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="text-sm text-muted">
                No knowledge base attached. The agent will rely only on the
                requirement.
              </p>
            )}
          </Panel>

          <Panel title="Your requirement">
            <p className="text-sm leading-relaxed text-ink/80">{req.brief}</p>
          </Panel>

          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="inline-flex items-center gap-1.5 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-ink/[0.03]"
            >
              <ArrowLeft size={15} /> Back
            </button>
            <button
              type="button"
              onClick={handleGenerateQuestions}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-primary-hover disabled:opacity-50"
            >
              {loading ? (
                <Loader2 size={15} className="animate-spin" />
              ) : (
                <Sparkles size={15} />
              )}
              Generate clarification questions
            </button>
          </div>
        </div>
      )}

      {/* Step 3: Intake */}
      {step === 3 && req && (
        <div className="space-y-4">
          {loading ? (
            <Panel title="Generating questions…">
              <Loading label="Analyzing your requirement and documents" />
            </Panel>
          ) : req.questions.length === 0 ? (
            <Panel title="No clarification needed">
              <p className="text-sm text-muted">
                The requirement was clear enough that no further questions were
                generated. You can proceed to the preview.
              </p>
              <div className="mt-4 flex justify-end">
                <button
                  type="button"
                  onClick={handleSubmitAnswers}
                  className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-primary-hover"
                >
                  Generate preview <ArrowRight size={15} />
                </button>
              </div>
            </Panel>
          ) : (
            <>
              <Panel title={`Answer up to ${req.questions.length} questions`}>
                <div className="space-y-4">
                  {req.questions.map((q) => (
                    <div key={q.id}>
                      <label className="mb-1.5 block text-sm font-medium text-ink">
                        {q.order_index + 1}. {q.question}
                      </label>
                      <textarea
                        value={answers[q.id] ?? ""}
                        onChange={(e) =>
                          setAnswers((prev) => ({
                            ...prev,
                            [q.id]: e.target.value,
                          }))
                        }
                        rows={2}
                        placeholder="Your answer…"
                        className="w-full resize-none rounded-md border border-line bg-bg px-3 py-2 text-sm focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary/40"
                      />
                    </div>
                  ))}
                </div>
              </Panel>
              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-ink/[0.03]"
                >
                  <ArrowLeft size={15} /> Back
                </button>
                <button
                  type="button"
                  onClick={handleSubmitAnswers}
                  disabled={loading}
                  className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-50"
                >
                  {loading ? (
                    <Loader2 size={15} className="animate-spin" />
                  ) : null}
                  Submit & generate preview
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* Step 4: Preview */}
      {step === 4 && req && req.spec && (
        <div className="space-y-4">
          <Panel title="Review and refine required answer topics">
            <p className="mb-2 text-xs text-muted">One topic per line. Narrow topics to what your documents actually establish, or add missing topics before grounding. Saving clears any previous grounding report.</p>
            <textarea value={topicsDraft} onChange={e=>setTopicsDraft(e.target.value)} rows={4} className="w-full rounded-md border border-line bg-bg px-3 py-2 text-sm" />
            <button type="button" onClick={()=>void handleSaveTopics()} disabled={loading} className="mt-2 rounded-md border border-line px-3 py-2 text-xs disabled:opacity-50">{loading?"Saving…":"Save reviewed topics"}</button>
          </Panel>
          {loading ? (
            <Panel title="Building preview…">
              <Loading label="Deriving the agent specification" />
            </Panel>
          ) : (
            <>
              <Panel title="Requirements preview">
                <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-muted">
                      Agent name
                    </dt>
                    <dd className="mt-1 text-sm font-semibold text-ink">
                      {req.spec.agent_name}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-muted">
                      Tone
                    </dt>
                    <dd className="mt-1 text-sm text-ink">{req.spec.tone}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs font-medium uppercase tracking-wide text-muted">
                      Purpose
                    </dt>
                    <dd className="mt-1 text-sm text-ink">{req.spec.purpose}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-muted">
                      Target audience
                    </dt>
                    <dd className="mt-1 text-sm text-ink">
                      {req.spec.target_audience}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-muted">
                      Scope
                    </dt>
                    <dd className="mt-1 text-sm text-ink">{req.spec.scope}</dd>
                  </div>
                </dl>
              </Panel>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <Panel title="Must answer">
                  <ul className="space-y-1.5">
                    {req.spec.must_answer_topics.length > 0 ? (
                      req.spec.must_answer_topics.map((t, i) => (
                        <li
                          key={i}
                          className="flex items-start gap-1.5 text-sm text-ink"
                        >
                          <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-primary" />
                          {t}
                        </li>
                      ))
                    ) : (
                      <li className="text-sm text-muted">None</li>
                    )}
                  </ul>
                </Panel>
                <Panel title="Must refuse">
                  <ul className="space-y-1.5">
                    {req.spec.must_refuse_topics.length > 0 ? (
                      req.spec.must_refuse_topics.map((t, i) => (
                        <li
                          key={i}
                          className="flex items-start gap-1.5 text-sm text-ink"
                        >
                          <XCircle size={14} className="mt-0.5 shrink-0 text-red-500" />
                          {t}
                        </li>
                      ))
                    ) : (
                      <li className="text-sm text-muted">None</li>
                    )}
                  </ul>
                </Panel>
                <Panel title="Unsupported">
                  <ul className="space-y-1.5">
                    {req.spec.unsupported_topics.length > 0 ? (
                      req.spec.unsupported_topics.map((t, i) => (
                        <li
                          key={i}
                          className="flex items-start gap-1.5 text-sm text-ink"
                        >
                          <AlertCircle size={14} className="mt-0.5 shrink-0 text-amber-500" />
                          {t}
                        </li>
                      ))
                    ) : (
                      <li className="text-sm text-muted">None</li>
                    )}
                  </ul>
                </Panel>
              </div>

              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-ink/[0.03]"
                >
                  <ArrowLeft size={15} /> Back
                </button>
                <button
                  type="button"
                  onClick={handleGroundability}
                  disabled={loading}
                  className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-50"
                >
                  {loading ? (
                    <Loader2 size={15} className="animate-spin" />
                  ) : (
                    <ShieldCheck size={15} />
                  )}
                  Run groundability analysis
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* Step 5: Groundability */}
      {step === 5 && req && req.groundability && (
        <div className="space-y-4">
          <Panel title="Groundability analysis">
            <p className="mb-4 text-sm text-muted">
              Similarity retrieves candidate passages; a semantic evidence review
              assesses whether those passages actually support each required topic.
            </p>
            <div className={`mb-4 rounded-md border px-3 py-2 text-sm ${
              req.groundability.decision === "ALLOW"
                ? "border-primary/20 bg-primary/5 text-primary"
                : req.groundability.decision === "BLOCK"
                  ? "border-red-200 bg-red-50 text-red-700"
                  : "border-amber-200 bg-amber-50 text-amber-800"
            }`}>
              Decision: <strong>{req.groundability.decision ?? "WARN"}</strong>
              {req.groundability.recommendations?.map((item) => (
                <p key={item} className="mt-1">{item}</p>
              ))}
            </div>
            <div className="space-y-3">
              {req.groundability.topics.map((t: GroundabilityTopic, i) => {
                const style = GROUND_STYLES[t.status] ?? GROUND_STYLES.unsupported;
                const Icon = style.icon;
                return (
                  <div
                    key={i}
                    className={`rounded-lg border ${style.className} p-3`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Icon size={15} />
                        <span className="text-sm font-medium">{t.topic}</span>
                      </div>
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-medium">{style.label}</span>
                        {t.top_score !== null && (
                          <span className="text-muted">
                            · score {t.top_score.toFixed(3)}
                          </span>
                        )}
                      </div>
                    </div>
                    {t.evidence.length > 0 && (
                      <div className="mt-2 space-y-1.5">
                        {t.evidence.map((e, j) => (
                          <div
                            key={j}
                            className="rounded bg-white/60 px-2.5 py-1.5 text-xs text-ink/70"
                          >
                            <span className="font-medium text-ink/80">
                              {e.document}
                            </span>
                            {e.score !== null && (
                              <span className="ml-1 text-muted">
                                ({e.score.toFixed(3)})
                              </span>
                            )}
                            <p className="mt-0.5 line-clamp-2">
                              {e.text_preview}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                    {t.missing_information?.map((item) => (
                      <p key={item} className="mt-2 text-xs text-amber-800">Missing: {item}</p>
                    ))}
                  </div>
                );
              })}
            </div>
            {req.groundability.decision === "WARN" && (
              <label className="mt-4 flex items-start gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  checked={allowWarnings}
                  onChange={(event) => setAllowWarnings(event.target.checked)}
                  className="mt-1"
                />
                I reviewed the grounding warnings and want to continue.
              </label>
            )}
          </Panel>

          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setStep(4)}
              className="inline-flex items-center gap-1.5 rounded-md border border-line px-4 py-2 text-sm font-medium text-ink hover:bg-ink/[0.03]"
            >
              <ArrowLeft size={15} /> Back
            </button>
            <button
              type="button"
              onClick={handleGenerateAgent}
              disabled={loading || req.groundability.decision === "BLOCK" || (req.groundability.decision === "WARN" && !allowWarnings)}
              className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-50"
            >
              {loading ? <Loader2 size={15} className="animate-spin" /> : <Sparkles size={15} />}
              Generate agent
            </button>
          </div>
        </div>
      )}

      {/* Step 6: Generated declarative agent */}
      {step === 6 && generatedAgent && (
        <div className="space-y-4">
          <Panel title="Agent created">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-lg font-semibold text-ink">{generatedAgent.name}</h2>
                <p className="mt-1 text-sm text-muted">{generatedAgent.description}</p>
              </div>
              <span className="rounded-full bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
                Version {generatedAgent.current_version}
              </span>
            </div>
            <div className="mt-4 space-y-2 text-sm">
              <p><strong>Tools:</strong> {generatedAgent.current_definition.tools.join(", ") || "None"}</p>
              <p><strong>Grounded answers:</strong> {generatedAgent.current_definition.safety.grounded_answers_only ? "Required" : "Optional"}</p>
              <p><strong>Citations:</strong> {generatedAgent.current_definition.safety.citation_required ? "Required" : "Optional"}</p>
            </div>
            <details className="mt-4">
              <summary className="cursor-pointer text-sm font-medium text-primary">View declarative definition</summary>
              <pre className="mt-2 max-h-96 overflow-auto rounded-md bg-bg p-3 text-xs">{JSON.stringify(generatedAgent.current_definition, null, 2)}</pre>
            </details>
          </Panel>
          <div className="flex justify-end">
            <button type="button" onClick={reset} className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-primary-hover">
              <Sparkles size={15} /> Start a new requirement
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
