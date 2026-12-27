import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQueryClient, useMutation } from '@tanstack/react-query';
import { review, type DataRow } from '../../services/reports';

const labels: Record<string, string> = {
  resolution_days: 'Dias até resolução',
  divergence_rate: 'Divergência (%)',
  potential_rate: 'Taxa potencial (%)',
  escape_scenarios: 'Cenários de escapes',
  escape_matrix: 'Matriz de escapes',
  scenario_coverage: 'Cobertura por cenário',
  requirement_ids: 'Requisitos citados',
  case_ids: 'Testes analisados',
  requirement_summary: 'Parecer de requisitos',
  test_summary: 'Parecer de testes',
  problem: 'Problema',
  actual: 'Comportamento observado',
  expected: 'Resultado esperado',
  condition: 'Condição',
  observable: 'Observação',
  operation: 'Operação',
  validity: 'Validade local',
  audited: 'Critérios avaliados',
  adjusted: 'Após revisão',
  tickets: 'Tickets',
  summary: 'Resumo',
  escapes: 'Escapes por modo',
  inconsistencies: 'Revisão cadastral',
  evolution: 'Evolução',
  products: 'Produtos',
  matrix: 'Matriz de cobertura',
  quality: 'Deficiências de qualidade',
  trace: 'Rastreabilidade',
  coverage: 'Cobertura',
  efficiency: 'Processamento',
  recurrence: 'Possíveis recorrências',
  processing: 'Erros do lote',
  count: 'Registros',
  rate: 'Taxa (%)',
  mode: 'Modo',
  period: 'Período',
  declared: 'Declarados',
  potential: 'Potenciais adicionais',
  confirmed: 'Confirmados na revisão',
  divergence: 'Divergências',
  filled: 'Preenchimento (%)',
  requirements: 'Requisitos',
  tests: 'Testes',
  score: 'Nota média',
  scenarios: 'Cenários',
  gaps: 'Gaps',
  ticket: 'Ticket',
  audit: 'Auditoria',
  date: 'Data',
  title: 'Título',
  type: 'Tipo',
  state: 'Estado',
  revision: 'Revisão',
  field: 'Campo de produção',
  modes: 'Modos',
  signal: 'Evidência',
  quote: 'Trecho',
  reason: 'Justificativa',
  confidence: 'Confiança',
  classification: 'Classificação',
  review: 'Revisão humana',
  comment: 'Comentário',
  origin: 'Origem do modo',
  product: 'Produto',
  area: 'Área',
  iteration: 'Iteração',
  severity: 'Severidade',
  release: 'Versão',
  execution: 'Execução',
  position: 'Cenário',
  behavior: 'Comportamento',
  reviewed: 'Revisado',
  priority: 'Prioridade',
  action: 'Ação sugerida',
  evaluation: 'Avaliação',
  failure: 'Falha técnica',
  error: 'Erro',
  model: 'Modelo',
  seconds: 'Segundos',
  assigned_to: 'Responsável',
  deficiencies: 'Deficiências',
  similar: 'Semelhantes',
  indicator: 'Critério',
  total: 'Total',
  partial: 'Parcial',
  missing: 'Ausente',
  uncertain: 'Inconclusivo',
  unavailable: 'Sem resultado',
  denominator: 'Denominador',
  reused: 'Com reúso',
  failures: 'Falhas',
  missing_scenarios: 'Sem cenários',
  formal_rate: 'Vínculos formais (%)',
  formal: 'Formal',
  inferred: 'Inferido',
  requirement_id: 'Requisito',
  case_id: 'Teste',
  issue: 'Ocorrência',
  band: 'Nota',
  incorrect: 'Possível marcação incorreta',
  conflict: 'Informação conflitante',
  unknown: 'Sem informação',
  negative: 'Negativa',
  positive: 'Positiva',
  absent: 'Sem indício',
  high: 'Alta',
  medium: 'Média',
  low: 'Baixa',
  description: 'Descrição',
  tags: 'Tags',
  production: 'Produção',
  acceptance: 'Aceite',
  impact: 'Impacto',
  environment: 'Ambiente',
  evidence: 'Evidências',
  component: 'Componente',
  numerator: 'Numerador',
  duration: 'Duração',
  created: 'Criação',
  changed: 'Alteração',
};
export const label = (key: string) => labels[key] ?? key;
export const show = (v: DataRow[string], key = '') => {
  if (v == null || v === '') return '—';
  if (typeof v === 'boolean') return v ? 'Sim' : 'Não';
  if (Array.isArray(v)) return v.map((k) => label(String(k))).join(', ') || '—';
  if (key === 'classification')
    return v === 'missing'
      ? 'Possível omissão'
      : v === 'review'
        ? 'Revisar'
        : v === 'negative'
          ? 'Sem indicação'
          : label(String(v));
  return ['signal', 'confidence', 'origin', 'indicator'].includes(key)
    ? label(String(v))
    : String(v);
};
function Review({ row }: { row: DataRow }) {
  const [comment, set] = useState(String(row.comment || ''));
  const client = useQueryClient();
  const change = useMutation({
    mutationFn: review,
    onSuccess: () => client.invalidateQueries({ queryKey: ['reports'] }),
  });
  return (
    <details>
      <summary>Revisar #{row.ticket}</summary>
      <div className="stack">
        <strong>
          {show(row.classification, 'classification')} · {show(row.field)}
        </strong>
        <p>{row.reason}</p>
        <blockquote>{row.quote || 'Sem trecho'}</blockquote>
        <label>
          Comentário
          <textarea
            value={comment}
            maxLength={1000}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <small>A revisão fica registrada localmente.</small>
        {[true, false].map((confirmed) => (
          <button
            key={String(confirmed)}
            disabled={change.isPending}
            onClick={() =>
              change.mutate({ confirmed, id: Number(row.audit), comment })
            }
          >
            {confirmed ? 'Confirmar escape' : 'Descartar escape'}
          </button>
        ))}
        {change.error && <span role="alert">{change.error.message}</span>}
        {change.isSuccess && <span role="status">Revisão salva.</span>}
      </div>
    </details>
  );
}
export function ReportTable({
  rows,
  name,
  url,
}: {
  rows: DataRow[];
  name: string;
  url: string;
}) {
  const [page, setPage] = useState(0);
  if (!rows.length) return <p>Nenhum registro para esta seleção.</p>;
  const columns = Object.keys(rows[0]).filter(
    (k) => k !== 'order' && k !== 'audit',
  );
  const last = Math.ceil(rows.length / 25) - 1;
  const current = Math.min(page, last);
  return (
    <>
      <div
        className="report-scroll"
        tabIndex={0}
        role="region"
        aria-label={label(name)}
      >
        <table>
          <thead>
            <tr>
              {rows[0].audit && <th>Validação</th>}
              {columns.map((k) => (
                <th key={k}>
                  {k === 'score' && name === 'tickets' ? 'Nota' : label(k)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(current * 25, current * 25 + 25).map((row, i) => (
              <tr key={String(row.audit ?? i)}>
                {row.audit && (
                  <td>
                    <Review row={row} />
                  </td>
                )}
                {columns.map((k) => {
                  const value = row[k];
                  const heat =
                    name === 'products' &&
                    typeof value === 'number' &&
                    ['requirements', 'tests', 'score'].includes(k);
                  return (
                    <td
                      key={k}
                      style={
                        heat
                          ? {
                              background:
                                'color-mix(in srgb, var(--accent) ' +
                                Math.max(
                                  0,
                                  100 -
                                    Number(value) * (k === 'score' ? 10 : 1),
                                ) *
                                  0.3 +
                                '%,var(--surface))',
                            }
                          : undefined
                      }
                    >
                      {k === 'ticket' ? (
                        <a target="_blank" rel="noreferrer" href={url + value}>
                          #{value}
                        </a>
                      ) : k === 'evaluation' ? (
                        <Link to={'/history/' + row.ticket + '/' + value}>
                          Abrir #{value}
                        </Link>
                      ) : (
                        show(value, k)
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {last > 0 && (
        <div className="row">
          <button disabled={!current} onClick={() => setPage(current - 1)}>
            Anterior
          </button>
          {current + 1} / {last + 1}
          <button
            disabled={current === last}
            onClick={() => setPage(current + 1)}
          >
            Próxima
          </button>
        </div>
      )}
    </>
  );
}
