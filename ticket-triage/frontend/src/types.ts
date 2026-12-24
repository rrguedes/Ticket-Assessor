export type Check =
  'documents' | 'test_cases' | 'existing_defects' | 'additional_coverage';
export type ReviewedProposals = {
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
export type Evaluation = Summary & {
  model?: string | null;
  quality_audit?: {
    prompt_version: string;
    summary: string;
    findings: Record<string, string | boolean | null>;
    points: Record<string, number>;
    limits: string[];
  } | null;
  case_proposals?: ReviewedProposals | null;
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
