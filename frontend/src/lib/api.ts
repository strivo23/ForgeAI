import axios from "axios";
import type {
  DocumentItem,
  Agent,
  AgentDetail,
  AgentVersionItem,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  GroundabilityReport,
  HealthResponse,
  IntakeQuestion,
  KnowledgeBase,
  KnowledgeBaseDetail,
  OllamaModel,
  OllamaStatusResponse,
  RequirementDetail,
  RequirementSpec,
} from "../types";

// All requests go to /api, which Vite proxies to the FastAPI backend.
const api = axios.create({ baseURL: "/api", timeout: 300_000 });

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export async function getOllamaStatus(): Promise<OllamaStatusResponse> {
  const { data } = await api.get<OllamaStatusResponse>("/ollama/status");
  return data;
}

export async function getOllamaModels(): Promise<OllamaModel[]> {
  const { data } = await api.get<OllamaModel[]>("/ollama/models");
  return data;
}

// ---------- Knowledge Bases ----------
export async function listKnowledgeBases(): Promise<KnowledgeBase[]> {
  const { data } = await api.get<KnowledgeBase[]>("/knowledge");
  return data;
}

export async function getKnowledgeBase(id: string): Promise<KnowledgeBaseDetail> {
  const { data } = await api.get<KnowledgeBaseDetail>(`/knowledge/${id}`);
  return data;
}

export async function createKnowledgeBase(
  name: string,
  description?: string
): Promise<KnowledgeBase> {
  const { data } = await api.post<KnowledgeBase>("/knowledge", {
    name,
    description: description ?? null,
  });
  return data;
}

export async function deleteKnowledgeBase(id: string): Promise<void> {
  await api.delete(`/knowledge/${id}`);
}

// ---------- Documents ----------
export async function listDocuments(
  knowledgeBaseId?: string
): Promise<DocumentItem[]> {
  const { data } = await api.get<DocumentItem[]>("/documents", {
    params: knowledgeBaseId ? { knowledge_base_id: knowledgeBaseId } : {},
  });
  return data;
}

export async function getSupportedTypes(): Promise<string[]> {
  const { data } = await api.get<string[]>("/documents/supported-types");
  return data;
}

export async function uploadDocument(
  file: File,
  knowledgeBaseId?: string
): Promise<DocumentItem> {
  const form = new FormData();
  form.append("file", file);
  if (knowledgeBaseId) form.append("knowledge_base_id", knowledgeBaseId);
  const { data } = await api.post<DocumentItem>("/documents/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function deleteDocument(id: string): Promise<void> {
  await api.delete(`/documents/${id}`);
}
export async function reindexDocument(id: string): Promise<DocumentItem> { const { data } = await api.post<DocumentItem>(`/documents/${id}/reindex`); return data; }
export type SearchChunk = { id: string; document_id: string; chunk_index: number; text: string; score: number | null; document_name: string };
export async function searchKnowledgeBase(id: string, query: string): Promise<SearchChunk[]> { const { data } = await api.get<SearchChunk[]>(`/knowledge/${id}/search`, { params: { q: query, k: 5 } }); return data; }

// ---------- Requirements intake ----------
export async function createRequirement(
  brief: string,
  knowledgeBaseId?: string
): Promise<RequirementDetail> {
  const { data } = await api.post<RequirementDetail>("/requirements", {
    brief,
    knowledge_base_id: knowledgeBaseId ?? null,
  });
  return data;
}

export async function getRequirement(id: string): Promise<RequirementDetail> {
  const { data } = await api.get<RequirementDetail>(`/requirements/${id}`);
  return data;
}

export async function listRequirements(): Promise<RequirementDetail[]> {
  const { data } = await api.get<RequirementDetail[]>("/requirements");
  return data;
}

export async function generateQuestions(id: string): Promise<RequirementDetail> {
  const { data } = await api.post<RequirementDetail>(
    `/requirements/${id}/generate-questions`
  );
  return data;
}

export async function answerQuestions(
  id: string,
  answers: { question_id: string; answer: string }[]
): Promise<RequirementDetail> {
  const { data } = await api.post<RequirementDetail>(
    `/requirements/${id}/answer-questions`,
    { answers }
  );
  return data;
}

export async function generatePreview(id: string): Promise<RequirementDetail> {
  const { data } = await api.post<RequirementDetail>(
    `/requirements/${id}/preview`
  );
  return data;
}
export async function updateRequirementSpec(id: string, spec: RequirementSpec): Promise<RequirementDetail> { const { data } = await api.put<RequirementDetail>(`/requirements/${id}/spec`, spec); return data; }

export async function runGroundability(id: string): Promise<RequirementDetail> {
  const { data } = await api.post<RequirementDetail>(
    `/requirements/${id}/groundability`
  );
  return data;
}

// ---------- Agents ----------
export async function generateAgent(
  requirementId: string,
  allowWarnings = false
): Promise<AgentDetail> {
  const { data } = await api.post<AgentDetail>("/agents/generate", {
    requirement_id: requirementId,
    allow_warnings: allowWarnings,
  });
  return data;
}

export async function listAgents(): Promise<Agent[]> {
  const { data } = await api.get<Agent[]>("/agents");
  return data;
}

export async function getAgent(id: string): Promise<AgentDetail> {
  const { data } = await api.get<AgentDetail>(`/agents/${id}`);
  return data;
}

export async function getAgentVersions(id: string): Promise<AgentVersionItem[]> {
  const { data } = await api.get<AgentVersionItem[]>(`/agents/${id}/versions`);
  return data;
}

export async function archiveAgent(id: string): Promise<void> {
  await api.delete(`/agents/${id}`);
}
export async function updateAgent(id: string, changes: { description?: string; objective?: string; system_instructions?: string }): Promise<AgentDetail> { const { data } = await api.put<AgentDetail>(`/agents/${id}`, changes); return data; }

export async function chatWithAgent(
  id: string,
  message: string,
  conversationId?: string
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>(`/agents/${id}/chat`, {
    message,
    conversation_id: conversationId,
  });
  return data;
}

export async function listAgentConversations(id: string): Promise<ConversationSummary[]> {
  const { data } = await api.get<ConversationSummary[]>(`/agents/${id}/conversations`);
  return data;
}

export async function getConversation(id: string): Promise<ConversationDetail> {
  const { data } = await api.get<ConversationDetail>(`/conversations/${id}`);
  return data;
}

// ---------- Evaluations, optimization, reports and dashboard ----------
export type EvaluationSuite = { id: string; agent_id: string; case_count: number; status: string; created_at: string };
export type EvaluationRun = { id: string; agent_id: string; suite_id: string; status: string; total_cases: number; completed_cases: number; passed_cases: number; failed_cases: number; scores: Record<string, unknown>; created_at: string };
export type OptimizationRun = { id: string; agent_id: string; source_suite_id: string; status: string; completed_iterations: number; max_iterations: number; stop_reason?: string | null; created_at: string };
export type EvaluationReport = { run_id: string; agent?: { id: string; name: string } | null; version: number | null; status: string; total_cases: number; completed_cases: number; passed: number; failed: number; pass_rate: number | null; category_performance: Record<string, { cases: number; passed: number; pass_rate: number }>; failures: { case_id: string; category: string; input: string; response: string; reason: string }[]; recommendation: string; created_at: string | null };

export async function generateEvaluationSuite(id: string): Promise<EvaluationSuite> { const { data } = await api.post(`/agents/${id}/evaluations/generate`); return data; }
export async function listEvaluationSuites(id: string): Promise<EvaluationSuite[]> { const { data } = await api.get(`/agents/${id}/evaluation-suites`); return data; }
export async function runEvaluation(id: string, suiteId: string): Promise<EvaluationRun> { const { data } = await api.post(`/agents/${id}/evaluations/run`, { suite_id: suiteId }); return data; }
export async function listEvaluations(id: string): Promise<EvaluationRun[]> { const { data } = await api.get(`/agents/${id}/evaluations`); return data; }
export async function getEvaluation(id: string): Promise<EvaluationRun & { results: any[] }> { const { data } = await api.get(`/evaluations/${id}`); return data; }
export async function startOptimization(id: string, suiteId: string): Promise<OptimizationRun> { const { data } = await api.post(`/agents/${id}/optimize`, { suite_id: suiteId, max_iterations: 3 }); return data; }
export async function listOptimizations(id: string): Promise<OptimizationRun[]> { const { data } = await api.get(`/agents/${id}/optimization-history`); return data; }
export async function listReports(): Promise<EvaluationReport[]> { const { data } = await api.get<EvaluationReport[]>("/reports"); return data; }
export async function getReport(id: string): Promise<EvaluationReport> { const { data } = await api.get<EvaluationReport>(`/reports/${id}`); return data; }
export async function downloadReport(id: string, format: "json" | "pdf"): Promise<void> { const response = await api.get(`/reports/${id}/export`, { params: { format }, responseType: "blob" }); const url = URL.createObjectURL(response.data); const link = document.createElement("a"); link.href = url; link.download = `forgeai-report-${id}.${format}`; link.click(); URL.revokeObjectURL(url); }
export async function getDashboardSummary(): Promise<{ agents: number; evaluation_runs: number; average_pass_rate: number | null; active_pipelines: number; agent_performance: { agent_id: string; name: string; run_count: number; average_pass_rate: number; last_run_at: string | null }[] }> { const { data } = await api.get("/dashboard/summary"); return data; }
export async function getDashboardActivity(): Promise<{ type: string; id: string; label: string; created_at: string | null }[]> { const { data } = await api.get("/dashboard/activity"); return data; }
