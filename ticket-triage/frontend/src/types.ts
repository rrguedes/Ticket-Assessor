import type { Language } from './i18n';

export type Check =
  | 'requirements'
  | 'documents'
  | 'test_cases'
  | 'existing_defects'
  | 'additional_coverage'
  | 'requirement_review';
export type Artifact = { language: Language; version: string };
export type RequirementReport = {
  artifact?: Artifact | null;
  ticket_id: string;
  clarification_questions: string[];
  requirements: {
    identifier: string;
    title: string;
    statement: string;
    category: string;
    safety: string;
    safety_rationale: string;
    safety_evidence: string | null;
    rationale: string;
    source_ids: string[];
    ticket_source: string;
    parent: string | null;
    allocation: string | null;
    modes: string[];
    business_rules: string[];
    verification_methods: string[];
    verification_strategy: string;
    acceptance_criteria: string[];
    verification_organization: string | null;
    owner: string | null;
    priority: string | null;
    criticality: string | null;
    implementation_risk: string | null;
    author: string;
    verification_status: string;
    validation_status: string;
  }[];
};
export type ReviewedProposals = {
  artifact?: Artifact | null;
  ticket_id: string;
  unreviewed_cases?: number[];
  proposals: {
    rationale: string;
    clarification_questions: string[];
    cases: {
      title: string;
      objective: string;
      preconditions: string[];
      steps: {
        test_step: number;
        step_action: string;
        step_expected: string;
      }[];
    }[];
  };
};
export type Summary = {
  analysis_language?: Language | null;
  id: number;
  ticket_id: string;
  ticket_title: string | null;
  ticket_type: string | null;
  score: number;
  evaluated_at: string;
  duration_seconds: number | null;
  cache_hit: boolean | null;
};
export type TicketSuggestion = Pick<Summary, 'ticket_id' | 'ticket_title'>;
export type Row = Summary & {
  requested_checks?: Check[] | null;
  has_proposals?: boolean;
  has_requirements?: boolean;
  high_similarity: boolean;
  coverage_checked: boolean;
};
export type Overview = {
  project: string;
  ticket_base: string;
  model_name?: string | null;
  items: Row[];
};
export type Defect = {
  defect_id: number;
  project: string;
  title: string;
  priority?: string;
  created_at?: string;
  state?: string;
  url: string;
  content: string;
};
export type Comparison = {
  defect_id: number;
  similarity: 'Alta' | 'Média' | 'Baixa';
  justification: string;
  differences: string;
};
export type Coverage =
  'Total' | 'Parcial' | 'Não identificada' | 'Inconclusiva';
export type TestCaseAnalysis = {
  analysis: {
    test_case_id: number;
    similarity: Comparison['similarity'];
    coverage: Coverage;
    justification: string;
    covered_scenarios: string[];
    coverage_gaps: string[];
  }[];
  overall_coverage: Coverage;
  conclusion: string;
};
type EvaluationArtifacts = Partial<
  Record<'quality' | 'requirements' | 'test_cases' | 'existing_defects', Artifact>
>;
export type Evaluation = Summary & {
  artifacts?: EvaluationArtifacts;
  analysis_metadata?: Partial<{
    analysis_language: Language | null;
    artifacts: EvaluationArtifacts;
    mode: 'full' | 'incremental' | 'pending' | 'stale';
    revision: number | null;
    previous_id: number | null;
    reasons: Record<string, string>;
    reused: string[];
    retryable: string[];
  }> | null;
  model?: string | null;
  quality_audit?: {
    prompt_version: string;
    summary: string;
    findings: Record<
      string,
      | string
      | boolean
      | null
      | {
          status: 'present' | 'partial' | 'absent';
          evidence: string | null;
        }
    >;
    points: Record<string, number>;
    limits: string[];
  } | null;
  case_proposals?: ReviewedProposals | null;
  requirement_proposals?: RequirementReport | null;
  requirement_coverage?: {
    status: 'covered' | 'partially_covered' | 'not_covered' | 'inconclusive';
    summary: string;
    gaps: { description: string; recommendation: string }[];
    requirements: {
      requirement_id: number;
      evidence: string;
      justification: string;
    }[];
    candidates: {
      requirement_id: number;
      title: string;
      requirement_type: string;
      state: string;
      revision: number;
      project: string;
      hierarchy: string;
      url: string;
      content: string;
    }[];
  } | null;
  test_case_analysis?: TestCaseAnalysis | null;
  ticket_state?: string;
  ticket_description?: string;
  original_ticket?: Record<string, unknown>;
  requested_checks?: Check[];
  verdict: string;
  feedback: string;
  strengths: string[];
  additional_questions: string[];
  test_case_coverage?: string;
  consulted_requirements: {
    collection: string;
    page?: number;
    content: string;
  }[];
  consulted_test_cases: {
    case_id: number;
    title: string;
    url: string;
    products: string[];
    content: string;
  }[];
  existing_defect_analysis?: string;
  consulted_defects: Defect[];
};
export type Evidence = { title: string; content: string };
export type StreamEvent =
  | { type: 'status' | 'preview' | 'error'; data: string }
  | { type: 'result'; data: Evaluation };
