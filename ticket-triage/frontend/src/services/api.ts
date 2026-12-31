import { t } from '../i18n';
import { apiFetch } from './http';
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
  const response = await apiFetch(
    base + 'evaluations/' + id + '/requirement-proposals',
    'proposeRequirements',
    {
      method: 'POST',
      signal,
    },
  );
  return response.json();
}
export async function proposeCases(
  id: number,
  signal: AbortSignal,
): Promise<ReviewedProposals> {
  const response = await apiFetch(
    base + 'evaluations/' + id + '/test-case-proposals',
    'proposeCases',
    {
      method: 'POST',
      signal,
    },
  );
  return response.json();
}
async function read<T>(path: string): Promise<T> {
  const res = await apiFetch(base + path, 'read');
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
  const health = await apiFetch('/triage/healthz', 'health', { signal, cache: 'no-store' });
  const { quality_version } = await health.json();
  if (!quality_version?.startsWith('quality-v2-')) {
    throw Error(t('services.version'));
  }
  const res = await apiFetch(base + 'evaluate/stream', 'evaluate', {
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
  if (!res.body) throw Error(t('services.evaluate'));
  for await (const e of events(res.body)) {
    if (e.type === 'error') throw Error(e.data);
    if (e.type === 'result') return e.data;
    onEvent(e);
  }
  throw Error(t('services.interrupted'));
}
