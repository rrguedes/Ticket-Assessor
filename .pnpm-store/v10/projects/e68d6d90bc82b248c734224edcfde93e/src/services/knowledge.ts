export type Source =
  'requirements' | 'tests' | 'defects' | 'documents' | 'glossary';
export type Mode = 'full' | 'incremental';
export type Policy = {
  sources: Source[];
  interval_hours: number;
  schedule_mode: Mode;
  stale_hours: number;
  discover_after_sync: boolean;
  plan_id: number | null;
  suites: Record<string, string>;
};
export type SourceInfo = {
  source: Source;
  count: number | null;
  synced_at: string | null;
  status: 'ready' | 'missing' | 'stale' | 'unknown' | 'error';
  detail: string;
  products: Record<string, number>;
};
export type Overview = {
  project: string;
  policy: Policy;
  next_run: string | null;
  sources: SourceInfo[];
};
export type Job = {
  id: number;
  source: Source | 'all';
  mode: Mode;
  trigger: string;
  status:
    'queued' | 'running' | 'cancelled' | 'failed' | 'partial' | 'succeeded';
  progress: number;
  stage: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  results: Partial<
    Record<
      Source,
      {
        count?: number;
        changed?: number;
        embeddings?: number;
        proposals?: number;
        error?: string;
      }
    >
  >;
  error: string | null;
};

async function request<T>(path: string, options: RequestInit): Promise<T> {
  const r = await fetch('/triage/knowledge' + path, options);
  if (!r.ok) {
    const data = await r.json().catch(() => null);
    throw Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Não foi possível concluir a operação. Confira as configurações.',
    );
  }
  return r.status === 204 ? (undefined as T) : r.json();
}
function json(method: string, data: unknown) {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  };
}
export const overview = (signal: AbortSignal) =>
  request<Overview>('', { signal });
export const jobs = (signal: AbortSignal) =>
  request<Job[]>('/jobs', { signal });
export const enqueue = (source: Job['source'], mode: Mode) =>
  request<Job>('/jobs', json('POST', { source, mode }));
export const cancel = (id: number) =>
  request<void>('/jobs/' + id, { method: 'DELETE' });
export const configure = (policy: Policy) =>
  request<Policy>('/settings', json('PUT', policy));
