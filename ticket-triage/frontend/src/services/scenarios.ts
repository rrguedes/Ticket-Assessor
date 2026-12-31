import { apiFetch } from './http';
import type { Artifact, Evaluation, TestCaseAnalysis } from '../types';

type Requirements = NonNullable<Evaluation['requirement_coverage']>;
export type Status = Requirements['status'];
export type Review = {
  requirements: Status;
  tests: Status;
  requirement_ids: number[];
  case_ids: number[];
  comment: string;
};
export type ScenarioResult = {
  scenario: { behavior: string; source: string };
  requirements: Requirements;
  cases: Evaluation['consulted_test_cases'];
  tests: TestCaseAnalysis;
  test_status: Status;
  diagnosis: string;
  pairs: {
    requirement_id: number;
    case_id: number;
    formal: boolean | null;
    inferred: boolean;
  }[];
};
type Version = {
  model: string;
  embedding_model: string;
  prompt_version: string;
};
type Report = Version & {
  artifact?: Artifact | null;
  project: string;
  results: ScenarioResult[];
  links: { source_id: number; target_id: number; relation: string }[] | null;
};
export type ScenarioData = {
  report: Report | null;
  reviews: Record<string, Review>;
};
type Metrics = {
  accuracy: number | null;
  recall: number | null;
  labeled: number;
  expected: number;
  false_gaps: number;
  false_coverage: number;
};
type Benchmark = Version & {
  samples: number;
  requirements: Metrics;
  tests: Metrics;
  mean_seconds: number;
};

async function request<T>(path: string, options: RequestInit): Promise<T> {
  const response = await apiFetch('/triage/tickets/' + path, 'readScenarios', options);
  return response.json();
}
const path = (id: number) => 'evaluations/' + id + '/scenarios';
export const scenarios = (id: number, signal: AbortSignal) =>
  request<ScenarioData>(path(id), { signal });
export const analyzeScenarios = (id: number) =>
  request<Report>(path(id), { method: 'POST' });
export const saveReview = (id: number, index: number, review: Review) =>
  request<Review>(path(id) + '/' + index + '/review', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(review),
  });
export const benchmark = (signal: AbortSignal) =>
  request<Benchmark[]>('scenario-benchmark', { signal });
