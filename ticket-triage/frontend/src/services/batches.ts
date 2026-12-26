export type Ticket = { id: number; title: string; type: string; state: string };
export const checks = {
  check_requirements: 'Requisitos',
  check_test_cases: 'Casos de teste',
  check_existing_defects: 'Defeitos similares',
  check_documents: 'Documentos',
};
export type Selection = {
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
    { evaluation_id: number | null; error: string | null }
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
export const enqueue = (data: Selection) => request<Batch>('', data);
export const control = (id: number, action: string) =>
  request<Batch>('/' + id + '/' + action, {});
