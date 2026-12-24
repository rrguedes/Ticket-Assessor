import type { Evaluation } from '../../types';
import { date, parseAnalysis } from '../../utils';
import { External, Empty } from '../../components/Common';
const rank = { Alta: 0, Média: 1, Baixa: 2 };
export function Defects({ item }: { item: Evaluation }) {
  const { analysis, conclusion } = parseAnalysis(item.existing_defect_analysis);
  const rows = item.consulted_defects
    .map((d) => ({ d, c: analysis.find((x) => x.defect_id === d.defect_id) }))
    .sort(
      (a, b) =>
        (a.c ? rank[a.c.similarity] : 3) - (b.c ? rank[b.c.similarity] : 3),
    );
  return (
    <div className="stack">
      {conclusion && <p className="notice">{conclusion}</p>}
      {rows.map(({ d, c }) => (
        <article className="evidence" key={d.project + d.defect_id}>
          <div className="row between">
            {c && (
              <span
                className={
                  'badge ' + ['red', 'amber', 'green'][rank[c.similarity]]
                }
              >
                {c.similarity} similaridade
              </span>
            )}
            <External href={d.url}>
              {d.project} <span className="ticket-id">#{d.defect_id}</span>
            </External>
          </div>
          <h3>{d.title}</h3>
          <small>
            Prioridade {d.priority || '—'} · {d.state} · Criação{' '}
            {date(d.created_at)}
          </small>
          {c && (
            <details open={c.similarity === 'Alta'}>
              <summary>Análise de similaridade</summary>
              <strong>Justificativa</strong>
              <p>{c.justification}</p>
              <strong>Diferenças</strong>
              <p>{c.differences}</p>
            </details>
          )}
          <details>
            <summary>Ticket original</summary>
            <p>{d.content}</p>
          </details>
        </article>
      ))}
      {!rows.length && !conclusion && (
        <Empty>Nenhum defeito semelhante encontrado.</Empty>
      )}
    </div>
  );
}
