import type {
  Check,
  ReviewedProposals,
  RequirementReport,
  Evaluation,
  Overview,
  StreamEvent,
  Evidence,
  TicketSuggestion,
} from '../types';
const base = '/triage/tickets/';
export async function proposeRequirements(
  id: number,
  signal: AbortSignal,
): Promise<RequirementReport> {
  const response = await fetch(
    base + 'evaluations/' + id + '/requirement-proposals',
    {
      method: 'POST',
      signal,
    },
  );
  if (!response.ok) throw Error('Falha ao gerar ou revisar requisitos.');
  return response.json();
}
export async function proposeCases(
  id: number,
  signal: AbortSignal,
): Promise<ReviewedProposals> {
  const response = await fetch(
    base + 'evaluations/' + id + '/test-case-proposals',
    {
      method: 'POST',
      signal,
    },
  );
  if (!response.ok) throw Error('Falha ao gerar ou revisar os casos de teste.');
  return response.json();
}
async function read<T>(path: string): Promise<T> {
  const res = await fetch(base + path);
  if (!res.ok) throw Error('Falha ao carregar dados. Tente novamente.');
  return res.json();
}
export const overview = () => read<Overview>('overview');
export const suggestions = () => read<TicketSuggestion[]>('suggestions');
export const versions = (id: string) =>
  read<Evaluation[]>('evaluations/' + encodeURIComponent(id));
export const evidence = (kind: string, q: string, page: number) =>
  read<Evidence[]>(
    'evidence/' + kind + '?q=' + encodeURIComponent(q) + '&offset=' + page * 20,
  );
export async function* events(
  body: ReadableStream<Uint8Array<ArrayBuffer>>,
): AsyncGenerator<StreamEvent> {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = '';
  try {
    while (true) {
      const { done, value } = await reader.read();
      pending += value ?? '';
      const lines = pending.split('\n');
      pending = done ? '' : lines.pop()!;
      for (const line of lines) if (line.trim()) yield JSON.parse(line);
      if (done) return;
    }
  } finally {
    await reader.cancel();
  }
}
export async function evaluate(
  id: string,
  checks: Check[],
  signal: AbortSignal,
  onEvent: (e: StreamEvent) => void,
  incremental = false,
) {
  const health = await fetch('/triage/healthz', { signal, cache: 'no-store' });
  if (!health.ok) throw Error('Não foi possível verificar a versão da API.');
  const { quality_version } = await health.json();
  if (!quality_version?.startsWith('quality-v2-')) {
    throw Error(
      'Versão da API incompatível. Reinicie o FastAPI e atualize a página antes de avaliar.',
    );
  }
  const res = await fetch(base + 'evaluate/stream', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ticket_id: id,
      ...(incremental ? { incremental: true } : {}),
      ...Object.fromEntries(
        checks
          .filter((c) => c !== 'requirement_review')
          .map((c) => [
            'check_' + (c === 'additional_coverage' ? 'test_cases' : c),
            true,
          ]),
      ),
    }),
  });
  if (!res.ok || !res.body)
    throw Error('Não foi possível iniciar a avaliação.');
  for await (const e of events(res.body)) {
    if (e.type === 'error') throw Error(e.data);
    if (e.type === 'result') return e.data;
    onEvent(e);
  }
  throw Error('A conexão foi encerrada antes do resultado.');
}
