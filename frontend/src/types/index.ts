// Shared TypeScript types for ForgeAI.

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  llm_provider: string;
  database_configured: boolean;
  ollama_available: boolean;
}

export interface OllamaStatusResponse {
  available: boolean;
  base_url: string;
  configured_model: string;
  model_installed: boolean;
}

export interface OllamaModel {
  name: string;
  size: number | null;
  parameter_size: string | null;
  quantization_level: string | null;
  modified_at: string | null;
  details: Record<string, unknown>;
}

// ---------- Documents & Knowledge Bases ----------
export interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  created_at: string;
}

export interface KnowledgeBaseDetail extends KnowledgeBase {
  documents: DocumentItem[];
}

export interface DocumentItem {
  id: string;
  knowledge_base_id: string | null;
  filename: string;
  file_type: string;
  file_size: number;
  status: string;
  error_message: string | null;
  chunk_count: number;
  created_at: string;
  indexed_at: string | null;
}

// ---------- Requirements intake ----------
export interface IntakeQuestion {
  id: string;
  order_index: number;
  question: string;
  answer: string | null;
}

export interface Requirement {
  id: string;
  brief: string;
  knowledge_base_id: string | null;
  status: string;
  spec: RequirementSpec | null;
  groundability: GroundabilityReport | null;
  created_at: string;
  updated_at: string;
}

export interface RequirementDetail extends Requirement {
  questions: IntakeQuestion[];
}

export interface RequirementSpec {
  agent_name: string;
  description?: string;
  purpose: string;
  objective?: string;
  target_audience: string;
  responsibilities?: string[];
  knowledge_requirements?: string[];
  scope: string;
  tone: string;
  must_answer_topics: string[];
  must_refuse_topics: string[];
  unsupported_topics: string[];
  allowed_tools?: string[];
  restrictions?: string[];
  escalation_rules?: string[];
  success_criteria?: string[];
}

export interface GroundabilityTopic {
  topic: string;
  status:
    | "supported"
    | "partially_supported"
    | "unsupported"
    | "contradicted"
    | "unassessed"
    | "no_knowledge_base";
  semantic_assessment?: string;
  top_score: number | null;
  missing_information?: string[];
  risk?: string | null;
  evidence: GroundabilityEvidence[];
}

export interface GroundabilityEvidence {
  document_id?: string;
  chunk_id?: string;
  document: string;
  chunk_index: number;
  score: number | null;
  text_preview: string;
  similarity?: number | null;
  excerpt?: string;
}

export interface GroundabilityReport {
  overall_status?: string;
  decision?: "ALLOW" | "WARN" | "BLOCK";
  supported_requirements?: string[];
  partially_supported_requirements?: string[];
  unsupported_requirements?: string[];
  topics: GroundabilityTopic[];
  risks?: string[];
  recommendations?: string[];
}

export interface AgentDefinition {
  schema_version: "1.0";
  agent_id: string;
  name: string;
  version: number;
  description: string;
  objective: string;
  system_instructions: string;
  persona: { name: string; tone: string; target_audience: string };
  knowledge: {
    knowledge_base_id: string | null;
    retrieval_enabled: boolean;
    top_k: number;
  };
  behavior: {
    must_answer: string[];
    must_refuse: string[];
    unsupported_topics: string[];
    escalation_rules: string[];
    response_style: string;
  };
  tools: string[];
  safety: {
    grounded_answers_only: boolean;
    refuse_unsupported_claims: boolean;
    citation_required: boolean;
    treat_documents_as_untrusted: boolean;
  };
}

export interface Agent {
  id: string;
  requirement_id: string | null;
  knowledge_base_id: string | null;
  name: string;
  description: string;
  status: string;
  current_version: number;
  created_at: string;
  updated_at: string;
}

export interface AgentDetail extends Agent {
  current_definition: AgentDefinition;
}

export interface AgentVersionItem {
  id: string;
  agent_id: string;
  version: number;
  definition: AgentDefinition;
  generation_metadata: Record<string, unknown>;
  created_at: string;
}

export interface ChatCitation {
  source_ref: string;
  chunk_id: string;
  document_id: string;
  document: string;
  chunk_index: number;
  excerpt: string;
}

export interface ChatResponse {
  answer: string;
  citations: ChatCitation[];
  tool_calls: { name: string; status: string; arguments: Record<string, unknown>; result: unknown }[];
  grounded: boolean;
  refused: boolean;
  conversation_id: string;
  agent_version: number;
}

export interface ConversationSummary {
  id: string;
  agent_id: string;
  agent_version_id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessageItem {
  id: string;
  role: string;
  content: string;
  citations: ChatCitation[];
  metadata_json: Record<string, unknown>;
  grounded: boolean | null;
  refused: boolean;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ConversationMessageItem[];
}
