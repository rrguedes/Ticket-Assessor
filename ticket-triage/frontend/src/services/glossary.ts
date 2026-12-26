export type Definition = {
  full_name: string;
  definition: string;
  category: string;
  aliases: string[];
  translations: string[];
  related: string[];
  reference: string;
};
export type Term = {
  term: string;
  scope: 'project' | 'global';
  draft: Definition;
};
export type Entry = Term & {
  id: number;
  revision: number;
  published: Definition | null;
  status:
    'discovered' | 'proposed' | 'approved' | 'review' | 'rejected' | 'obsolete';
  confidence: string;
  uncertainty: string;
  counts: Record<string, number>;
  evidence: { source: string; excerpt: string }[];
};
type Action = 'edit' | 'approve' | 'reject' | 'retire';
type GlossaryRequest =
  | { kind: 'create'; terms: Term[] }
  | { kind: 'discover'; term?: string }
  | {
      kind: 'decision';
      id: number;
      revision: number;
      action: Action;
      draft: Definition;
    };

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch('/triage/glossary' + path, init);
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Não foi possível processar o glossário. Confira os dados.',
    );
  }
  return response.json();
}
export const loadGlossary = (signal: AbortSignal) =>
  request<{ project: string; entries: Entry[] }>('', { signal });
export async function changeGlossary(input: GlossaryRequest) {
  const send = (body: unknown, method = 'POST') => ({
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (input.kind === 'discover')
    return request<Entry[]>(
      '/discover',
      send({
        term: input.term,
        force: !!input.term,
        limit: input.term ? 1 : 5,
      }),
    );
  if (input.kind === 'create') return request<Entry[]>('', send(input.terms));
  return [
    await request<Entry>(
      '/' + input.id,
      send(
        { action: input.action, revision: input.revision, draft: input.draft },
        'PUT',
      ),
    ),
  ];
}
