import { describe, it, expect } from 'vitest';
import { filterRows, parseAnalysis } from './utils';
import { events } from './services/api';
import type { Row } from './types';
import { matches, ticketIndex } from './features/evaluation/suggestions';

it('merges recent tickets and cached titles and ranks exact IDs first', () => {
  const old = { ticket_id: '420', ticket_title: 'Antes' };
  const index = ticketIndex([old, old], [
    { ticket_id: '420', ticket_title: 'Falha na comunicação' },
    { ticket_id: '42', ticket_title: 'Mapa' },
  ]);
  expect(matches(index, '')).toHaveLength(2);
  expect(matches(index, 'COMUNICACAO falha')[0].ticket_id).toBe('420');
  expect(matches(index, '#42')[0].ticket_id).toBe('42');
  expect(matches(index, '999')).toEqual([]);
});
describe('analysis', () => {
  it('supports legacy formats', () => {
    expect(parseAnalysis('análise antiga').conclusion).toBe('análise antiga');
    expect(parseAnalysis('{"dados":["texto"]}').conclusion).toContain('texto');
  });
  it('keeps structured comparisons', () => {
    const result = {
      analysis: [
        {
          defect_id: 23,
          similarity: 'Alta',
          justification: 'Causa',
          differences: 'Versão',
        },
      ],
      conclusion: 'Verificar',
    };
    expect(parseAnalysis(JSON.stringify(result))).toEqual(result);
  });
});
it('filters ids, titles and scores', () => {
  const rows = [
    { ticket_id: '14', score: 5, ticket_title: 'Mapa' },
    { ticket_id: '15', score: 9, ticket_title: 'Rota' },
  ] as Row[];
  expect(filterRows(rows, '#14', 0, 'low', 'score')).toEqual([rows[0]]);
  expect(filterRows(rows, 'rota', 0, 'high', 'score')).toEqual([rows[1]]);
  expect(filterRows(rows, '', 0, '', 'score')[0]).toBe(rows[1]);
});
it('parses split NDJSON and UTF-8 even without a final newline', async () => {
  const bytes = new TextEncoder().encode(
    '{"type":"preview","data":"ação"}\n{"type":"error","data":"fim"}',
  );
  const stream = new ReadableStream<Uint8Array<ArrayBuffer>>({
    start(c) {
      for (const b of bytes) c.enqueue(new Uint8Array([b]));
      c.close();
    },
  });
  const values = [];
  for await (const event of events(stream)) values.push(event.data);
  expect(values).toEqual(['ação', 'fim']);
});
