import { t, type Language } from '../i18n';
import { apiFetch } from './http';
export type Ticket = { id: number; title: string; type: string; state: string };
export const checks = {
  get check_requirements() { return t('services.requirements'); },
  get check_test_cases() { return t('services.testCases'); },
  get check_existing_defects() { return t('services.similarDefects'); },
  get check_documents() { return t('services.documents'); },
  get check_scenarios() { return t('services.scenarios'); },
};
export type Decision = {
  ticket_id: string;
  status: 'current' | 'pending' | 'stale';
  evaluation_id: number | null;
  execute: boolean;
  reuse: string[];
  reasons: Record<string, string>;
};
export type Selection = {
  purpose?: 'evaluation' | 'production';
  mode: 'incremental' | 'full' | 'pending' | 'stale';
  ids: number[];
  checks: Record<keyof typeof checks, boolean>;
};
export type Batch = {
  analysis_language?: Language | null;
  id: number;
  status: string;
  created_at: string;
  stage: string;
  progress: number;
  payload: Selection;
  results: Record<
    string,
    {
      audit_id?: number | null;
      evaluation_id: number | null;
      error: string | null;
      reused: boolean;
      skipped: boolean;
    }
  >;
};
async function request<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await apiFetch('/triage/batches' + path, 'batches', {
    signal,
    ...(body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {}),
  });
  return response.json();
}
export const filterOptions = (signal: AbortSignal) =>
  request<{
    types: Record<string, string[]>;
    areas: string[];
    iterations: string[];
    severities: string[];
  }>('/options', undefined, signal);
export const list = (signal: AbortSignal) =>
  request<Batch[]>('', undefined, signal);
export const preview = (filters: Record<string, unknown>) =>
  request<Ticket[]>('/preview', filters);
export const plan = (selection: Selection, signal: AbortSignal) =>
  request<Decision[]>('/plan', selection, signal);
export const enqueue = (data: Selection) => request<Batch>('', data);
export const control = (id: number, action: string) =>
  request<Batch>('/' + id + '/' + action, {});
