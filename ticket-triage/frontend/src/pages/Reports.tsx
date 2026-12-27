import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { download, readReport, type Filters } from '../services/reports';
import { list } from '../services/batches';
import { Trend } from '../features/reports/Trend';
import { ReportTable, label, show } from '../features/reports/ReportTable';

export default function Reports() {
  const [params] = useSearchParams();
  const initial: Filters = {
    dataset:
      params.get('dataset') === 'production' ? 'production' : 'evaluation',
    batch: Number(params.get('batch')) || undefined,
    perspective: params.has('history') ? 'history' : 'current',
    period: 'month',
    filters: {},
  };
  const [filters, set] = useState(initial);
  const [tab, select] = useState('');
  const production = filters.dataset === 'production';
  const jobs = useQuery({
    queryKey: ['batches'],
    queryFn: ({ signal }) => list(signal),
  });
  const result = useQuery({
    queryKey: ['reports', filters],
    queryFn: ({ signal }) => readReport(filters, signal),
    retry: false,
  });
  const save = useMutation({ mutationFn: download });
  const data = result.data;
  const tables = data?.tables ?? {};
  const active = tab in tables ? tab : production ? 'escapes' : 'coverage';
  const choices: Record<string, string[]> = {
    ...data?.choices,
    ...(production
      ? { issue: ['Divergência'] }
      : {
          band: ['0-5', '5-7', '7-9', '9-11'],
          trace: ['Vínculo ausente', 'Formal', 'Indisponível', 'Sem par'],
          gaps: ['Com lacunas'],
          issue: ['Falha técnica'],
        }),
  };
  const summary = tables.summary?.[0];
  return (
    <div className="stack kb reports">
      <div className="row between">
        <h1>Relatórios</h1>
        <Link to="/batches">Analisar tickets</Link>
      </div>
      <div className="row">
        {(['evaluation', 'production'] as const).map((d) => (
          <button
            key={d}
            aria-pressed={d === filters.dataset}
            onClick={() => {
              set({ ...filters, dataset: d, batch: undefined, filters: {} });
              select('');
            }}
          >
            {d === 'production'
              ? 'Escapes para produção'
              : 'Qualidade e cobertura'}
          </button>
        ))}
      </div>
      <section className="stack evidence scenario-form">
        <strong>
          {data?.project} ·{' '}
          {production ? 'Criação do defeito' : 'Data da avaliação'} (UTC)
        </strong>
        <div className="batch-grid">
          <label>
            Origem
            <select
              value={filters.batch ?? ''}
              onChange={(e) =>
                set({
                  ...filters,
                  batch: Number(e.target.value) || undefined,
                  filters: {},
                })
              }
            >
              <option value="">Projeto inteiro</option>
              {jobs.data
                ?.filter(
                  (j) =>
                    (j.payload.purpose ?? 'evaluation') === filters.dataset,
                )
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    Lote #{j.id}
                  </option>
                ))}
            </select>
          </label>
          {!production && !filters.batch && (
            <label>
              Perspectiva
              <select
                value={filters.perspective}
                onChange={(e) =>
                  set({ ...filters, perspective: e.target.value })
                }
              >
                <option value="current">Última por ticket no período</option>
                <option value="history">Todas as avaliações</option>
              </select>
            </label>
          )}
          <label>
            De
            <input
              type="date"
              value={filters.start ?? ''}
              max={filters.end}
              onChange={(e) =>
                set({ ...filters, start: e.target.value || undefined })
              }
            />
          </label>
          <label>
            Até
            <input
              type="date"
              value={filters.end ?? ''}
              min={filters.start}
              onChange={(e) =>
                set({ ...filters, end: e.target.value || undefined })
              }
            />
          </label>
          <label>
            Agrupar por
            <select
              value={filters.period}
              onChange={(e) => set({ ...filters, period: e.target.value })}
            >
              {Object.entries({
                week: 'Semana',
                month: 'Mês',
                quarter: 'Trimestre',
                year: 'Ano',
                release: 'Versão',
              }).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        </div>
        <details>
          <summary>
            Filtros adicionais ·{' '}
            {Object.values(filters.filters).filter(Boolean).length}
          </summary>
          <div className="batch-grid">
            {Object.entries(choices).map(([k, values]) => (
              <label key={k}>
                {label(k)}
                <select
                  value={filters.filters[k] ?? ''}
                  onChange={(e) =>
                    set({
                      ...filters,
                      filters: { ...filters.filters, [k]: e.target.value },
                    })
                  }
                >
                  <option value="">Todos</option>
                  {values.map((v) => (
                    <option key={v} value={v}>
                      {v === '9-11' ? '9 a 10' : show(v, k)}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        </details>
        <div className="row">
          <button
            onClick={() =>
              set({ ...initial, dataset: filters.dataset, batch: undefined })
            }
          >
            Limpar filtros
          </button>
          <button disabled={result.isFetching} onClick={() => result.refetch()}>
            Atualizar relatório
          </button>
          {['xlsx', 'csv'].map((kind) => (
            <button
              key={kind}
              disabled={!data || save.isPending}
              onClick={() => save.mutate({ filters, kind })}
            >
              Exportar {kind.toUpperCase()}
            </button>
          ))}
        </div>
      </section>
      {result.isFetching && <p role="status">Consolidando registros…</p>}
      {(result.error || save.error) && (
        <p role="alert">{(result.error || save.error)?.message}</p>
      )}
      {data && (
        <>
          <p>
            {production
              ? 'A taxa usa o campo marcado entre os defeitos auditados. Indica presença em produção, sem determinar onde o defeito foi descoberto. Modos podem se sobrepor.'
              : 'Cobertura total sobre classificações conclusivas (%). A matriz usa apenas cenários analisados. A intensidade no mapa de produtos aumenta quando a nota ou a cobertura diminui.'}
          </p>
          {!tables.tickets.length && (
            <p>
              {production
                ? 'Nenhuma auditoria encontrada. Em Análise em lote, escolha Auditoria de produção.'
                : 'Nenhuma avaliação com escopo verificado nesta seleção.'}
            </p>
          )}
          {!!summary && (
            <div className="metrics">
              {Object.entries(summary)
                .filter(([k]) => !['period', 'mode'].includes(k))
                .map(([k, v]) => (
                  <article key={k} className="panel">
                    <small>{label(k)}</small>
                    <h2>
                      {show(v)}
                      {v != null &&
                      [
                        'requirements',
                        'tests',
                        'filled',
                        'rate',
                        'divergence_rate',
                        'potential_rate',
                      ].includes(k)
                        ? '%'
                        : ''}
                    </h2>
                  </article>
                ))}
            </div>
          )}
          <section className="stack evidence scenario-form">
            <div className="row">
              {Object.keys(tables)
                .filter((k) => k !== 'summary')
                .map((k) => (
                  <button
                    key={k}
                    aria-pressed={active === k}
                    onClick={() => select(k)}
                  >
                    {label(k)}
                  </button>
                ))}
            </div>
            <h2>{label(active)}</h2>
            {['evolution', 'escapes'].includes(active) && (
              <Trend
                key={active + JSON.stringify(filters)}
                production={production}
                rows={tables[active] ?? []}
              />
            )}
            {active === 'escape_matrix' && (
              <p>
                Somente declarações com cenários na mesma revisão. A cobertura
                atual não comprova cobertura na data da entrega.
              </p>
            )}
            {active === 'matrix' && (
              <p>
                Linhas de requisitos e colunas de testes. Cenários indisponíveis
                ficam fora da matriz.
              </p>
            )}
            {active === 'tickets' && !production && (
              <p>
                Validade local compara índices, configurações, glossário e
                código disponíveis. Verifique a revisão remota e o modelo na
                análise individual.
              </p>
            )}
            {active === 'inconsistencies' && (
              <p>
                Abra Revisar para conferir a evidência e, se necessário,
                corrigir o cadastro no Azure DevOps. Uma revisão local não
                altera o campo original.
              </p>
            )}
            <ReportTable
              key={active + JSON.stringify(filters)}
              rows={tables[active] ?? []}
              name={active}
              url={data.url}
            />
          </section>
        </>
      )}
    </div>
  );
}
