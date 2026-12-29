export type ConfidenceLevel = "low" | "medium" | "high";

export type AnalysisDepth = "quick" | "standard" | "deep";

export type AnalysisCategory =
  | "business"
  | "product"
  | "technical"
  | "financial"
  | "career"
  | "other";

export type ResearchStatus = "ok" | "unavailable" | "failed" | "fixture";

export type ClaimType = "source-cited" | "assumption" | "estimate" | "opinion";

export type ObjectionSeverity = "low" | "medium" | "high";

export type ObjectionStatus = "open" | "addressed" | "unresolved";

export type RiskKind = "risk" | "opportunity";

export type CriterionRating = "strong" | "moderate" | "weak" | "uncertain";

export type NotApplicableCategory =
  | "assumptions"
  | "risks_and_opportunities"
  | "missing_evidence";

export interface ClarifyingQuestion {
  id: string;
  text: string;
}

export interface ClarifyingAnswer {
  id: string;
  text: string;
}

export interface AnalysisRequest {
  question: string;
  category: AnalysisCategory;
  depth?: AnalysisDepth;
  context?: string;
  constraints?: string[];
  clarifications?: ClarifyingAnswer[];
  project_context?: string;
  enabled_agents?: string[];
}

export interface EvidenceItem {
  source_id: string;
  title: string;
  url?: string;
  excerpt: string;
  provenance: string;
  is_synthetic?: boolean;
  retrieved_at?: string;
}

export interface Claim {
  id: string;
  text: string;
  claim_type: ClaimType;
  source_ids?: string[];
  agent_key?: string;
  is_key_claim?: boolean;
  downgraded_reason?: string | null;
}

export interface Assumption {
  id: string;
  text: string;
  impact_if_wrong: string;
  severity?: ObjectionSeverity;
}

export interface RiskOpportunity {
  id: string;
  kind?: RiskKind;
  title: string;
  description: string;
  severity?: ObjectionSeverity;
  mitigation?: string;
  related_claim_ids?: string[];
}

export interface Objection {
  id: string;
  target_claim_id: string;
  argument: string;
  severity: ObjectionSeverity;
  status?: ObjectionStatus;
  suggested_fix?: string;
}

export interface ObjectionRuling {
  objection_id: string;
  target_claim_id: string;
  severity: ObjectionSeverity;
  status: ObjectionStatus;
  ruling: string;
  supporting_source_ids?: string[];
}

export interface StrategyOption {
  id: string;
  title: string;
  summary: string;
  pros?: string[];
  cons?: string[];
  reversibility?: "low" | "medium" | "high";
  time_horizon?: string;
  estimated_effort?: string;
  source_ids?: string[];
}

export interface CriterionScore {
  criterion: string;
  option_id: string;
  assessment: string;
  rating?: CriterionRating;
}

export interface FinancialCalculationResult {
  name: string;
  monthly_net_burn_usd: number;
  post_change_monthly_net_usd: number;
  runway_months: number | null;
  horizon_net_cashflow_usd: number;
  payback_months: number | null;
  roi_percent: number | null;
  is_profitable: boolean;
  formula_note?: string;
}

export interface NotApplicableNote {
  category: NotApplicableCategory;
  reason: string;
}

export interface ConfidenceBreakdown {
  level: ConfidenceLevel;
  research_status: ResearchStatus;
  total_key_claims: number;
  sourced_key_claims: number;
  sourced_ratio: number;
  unresolved_high_objections: number;
  unresolved_medium_objections: number;
  reasons?: string[];
}

export interface DecisionReport {
  schema_version?: number;
  summary: string;
  recommendation: string;
  recommended_option_id?: string | null;
  rationale: string;
  options: StrategyOption[];
  comparison?: CriterionScore[];
  claims?: Claim[];
  assumptions?: Assumption[];
  risks_and_opportunities?: RiskOpportunity[];
  conflicts?: ObjectionRuling[];
  financial_results?: FinancialCalculationResult[];
  would_change_if?: string[];
  limitations?: string[];
  missing_evidence?: string[];
  sources?: EvidenceItem[];
  confidence: ConfidenceBreakdown;
  degraded?: boolean;
  errors?: string[];
  rejected_citations?: string[];
  downgraded_claim_ids?: string[];
  revision_count?: number;
  is_synthetic_evidence?: boolean;
  not_applicable_notes?: NotApplicableNote[];
}

export type AgentStepStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "skipped"
  | "failed";

export interface AgentTimelineStep {
  key: string;
  label: string;
  status: AgentStepStatus;
  promptVersion?: string;
  latencyMs?: number;
  attempts?: number;
  errorCode?: string;
  codeOnly?: boolean;
}
