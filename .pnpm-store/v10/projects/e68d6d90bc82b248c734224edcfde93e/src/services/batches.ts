export type Ticket = { id: number; title: string; type: string; state: string };
export const checks = {
  check_requirements: 'Requisitos',
  check_test_cases: 'Casos de teste',
  check_existing_defects: 'Defeitos similares',
  check_documents: 'Documentos',
  check_scenarios: 'Cenários e rastreabilidade',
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
  const response = await fetch('/triage/batches' + path, {
    signal,
    ...(body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw Error(
      typeof detail === 'string'
        ? detail
        : 'Confira os filtros e a quantidade de tickets.',
    );
  }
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
