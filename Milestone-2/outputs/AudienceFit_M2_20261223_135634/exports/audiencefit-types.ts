// Tipe hasil AudienceFitRAG.run() dan /api/recommend (dibuat otomatis oleh notebook M2)
export type Source = "eksplisit" | "pemetaan_dokumen" | "asumsi" | "tidak_diketahui";
export type Status = "ready" | "ready_with_assumptions" | "needs_clarification";
export interface TargetField { value: unknown; label: string; source: Source; evidence: string; chunk_ids: string[];
  confidence: string | null; model_feature: boolean; note: string; }
export interface RetrievalRow { chunk_id: string; dense: number; bm25: number; rrf: number; routed: boolean; score: number;
  rank: number; supported: boolean; support_reason: string; query: string; citation: string; doc_title: string;
  section: string; pages: string; snippet: string; }
export interface Factor { feature: string; label: string; contribution: number; }
export interface HistoryEvent { event: string; title: string; format: string; date: string; topic: string | null;
  relation: "same_child" | "same_parent" | "different_parent" | "unknown"; same_format: boolean; }
export interface RankingRow { display_rank: number; rank: number; pid: string; score: number; percentile: number;
  operational_rank: number; prior_count: number; recency_days: number; recent_90_count: number;
  same_format_count: number | null; title_similarity_max: number; domicile: string | null;
  domicile_match: boolean | null; limited_history: boolean; topic_same_child: number; topic_same_parent: number;
  factors: Factor[]; history: HistoryEvent[]; }
export interface CandidateReason { candidate_id: string; rank: number; reason: string; reference_ids: string[]; source: string; }
export interface Explanation { target_summary: string; assumptions_and_gaps: string[]; candidates: CandidateReason[];
  references_used: { chunk_id: string; why: string }[]; limitations: string[]; clarification_questions: string[]; }
export interface GuardrailIssue { stage: string; check: string; candidate?: string; detail: string; }
export interface RecommendResult {
  run_id: string; created_utc: string; scenario: string | null; input: string; status: Status;
  target: { fields: Record<string, TargetField>; assumptions: string[]; clarifications: string[];
            unsupported: { attribute: string; span: string }[]; unknown_terms: string[]; notes: string[]; };
  retrieval: Record<string, { query: string; value: unknown; facet: string; rows: RetrievalRow[] }>;
  model_input: { event_id: string; event_date: string; event_format: string | null; title: string; top_k: number };
  scoring: Record<string, unknown> & { primary_method: string; provisional: boolean; n_candidates: number; cutoff: string };
  ranking: RankingRow[]; operational: { pid: string; rank: number; score: number }[];
  explanation: Explanation; guardrail: GuardrailIssue[];
  generation: { mode: "llm" | "template"; provider: "groq" | "anthropic" | null; model: string | null; error: string | null };
  provenance: { index_version: string; embed_model: string; model: string; bundle_sha256: string; m1_protocol: string;
                reference_date: string };
}
export interface RecommendRequest { description: string; top_k?: number; location_policy?: "flag" | "filter" | "ignore";
  use_llm?: boolean; reference_date?: string; }
