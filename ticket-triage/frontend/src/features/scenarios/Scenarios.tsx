import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { External } from '../../components/Common';
import {
  analyzeScenarios,
  benchmark,
  saveReview,
  scenarios,
  type Review,
  type ScenarioData,
  type ScenarioResult,
  type Status,
} from '../../services/scenarios';

const levels: Record<Status, string> = {
  covered: 'Total',
  partially_covered: 'Parcial',
  not_covered: 'Não identificada',
  inconclusive: 'Inconclusiva',
};
function ids(text: string) {
  return text.trim()
    ? text
        .trim()
        .split(/[,\s]+/)
        .map(Number)
    : [];
}
function Feedback({
  id,
  index,
  review,
}: {
  id: number;
  index: number;
  review?: Review;
}) {
  const client = useQueryClient();
  const [error, setError] = useState('');
  const save = useMutation({
    mutationFn: (data: Review) => saveReview(id, index, data),
    onSuccess: (value) => {
      client.setQueryData<ScenarioData>(
        ['scenarios', id],
        (old) => old && { ...old, reviews: { ...old.reviews, [index]: value } },
      );
      client.invalidateQueries({ queryKey: ['scenario-benchmark'] });
    },
  });
  return (
    <details>
      <summary>
        {review ? 'Revisão salva · editar' : 'Revisar classificação'}
      </summary>
      <form
        className="stack scenario-form"
        onChange={() => {
          if (!save.isPending) save.reset();
          setError('');
        }}
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const data: Review = {
            requirements: form.get('requirements') as Status,
            tests: form.get('tests') as Status,
            requirement_ids: ids(String(form.get('requirement_ids'))),
            case_ids: ids(String(form.get('case_ids'))),
            comment: String(form.get('comment')),
          };
          for (const [status, values] of [
            [data.requirements, data.requirement_ids],
            [data.tests, data.case_ids],
          ] as const) {
            if (
              values.length > 50 ||
              values.some((n) => !Number.isSafeInteger(n) || n <= 0) ||
              new Set(values).size !== values.length ||
              (status === 'not_covered' && values.length)
            ) {
              setError(
                'Use até 50 IDs positivos distintos. Deixe os IDs vazios para cobertura não identificada.',
              );
              return;
            }
          }
          save.mutate(data);
        }}
      >
        <p>
          Informe a cobertura esperada e os IDs corretos, inclusive os que
          faltaram na busca. Separe os IDs por vírgula.
        </p>
        {(['requirements', 'tests'] as const).map((kind) => {
          const key = kind === 'requirements' ? 'requirement_ids' : 'case_ids';
          const name = kind === 'requirements' ? 'requisitos' : 'testes';
          return (
            <div className="scenario-fields" key={kind}>
              <label>
                Cobertura esperada de {name}
                <select
                  name={kind}
                  required
                  defaultValue={review?.[kind] ?? ''}
                >
                  <option value="">Selecione</option>
                  {Object.entries(levels).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                IDs de {name}
                <input name={key} defaultValue={review?.[key].join(', ')} />
              </label>
            </div>
          );
        })}
        <label>
          Justificativa
          <textarea
            name="comment"
            maxLength={1500}
            defaultValue={review?.comment}
          />
        </label>
        <button disabled={save.isPending}>
          {save.isPending ? 'Salvando…' : 'Salvar revisão'}
        </button>
        {save.isSuccess && <p role="status">Revisão registrada.</p>}
        {(error || save.isError) && (
          <p role="alert">{error || 'Não foi possível salvar a revisão.'}</p>
        )}
      </form>
    </details>
  );
}

function Evidence({ result: r }: { result: ScenarioResult }) {
  return (
    <>
      <div className="row">
        <span className="badge neutral">
          Requisitos · {levels[r.requirements.status]}
        </span>
        <span className="badge neutral">Testes · {levels[r.test_status]}</span>
      </div>
      <p className="notice">{r.diagnosis}</p>
      <p>{r.requirements.summary}</p>
      {r.requirements.gaps.map((gap, i) => (
        <p key={i}>
          <strong>{gap.description}</strong> {gap.recommendation}
        </p>
      ))}
      <p>{r.tests.conclusion}</p>
      {r.pairs.map((p) => (
        <p key={p.requirement_id + '-' + p.case_id}>
          #{p.requirement_id} ↔ #{p.case_id} ·{' '}
          {p.formal
            ? 'Vínculo de teste confirmado no DevOps'
            : p.formal === null
              ? 'DevOps indisponível'
              : 'Sem vínculo de teste no DevOps'}{' '}
          ·{' '}
          {p.inferred
            ? 'Cenário em comum sugerido pela IA'
            : 'Revisar correspondência neste cenário'}
        </p>
      ))}
      {!r.pairs.length && (
        <small>Nenhum par identificado entre os candidatos.</small>
      )}
      <details>
        <summary>Evidências de requisitos e testes</summary>
        {r.requirements.candidates.map((c) => {
          const match = r.requirements.requirements.find(
            (m) => m.requirement_id === c.requirement_id,
          );
          return (
            <section key={c.requirement_id}>
              <External href={c.url}>
                #{c.requirement_id} · {c.title}
              </External>
              <p>{match?.justification ?? 'Candidato consultado'}</p>
              {match ? (
                <blockquote>{match.evidence}</blockquote>
              ) : (
                <details>
                  <summary>Trecho consultado</summary>
                  <p>{c.content}</p>
                </details>
              )}
            </section>
          );
        })}
        {r.cases.map((c) => {
          const match = r.tests.analysis.find(
            (m) => m.test_case_id === c.case_id,
          );
          return (
            <section key={c.case_id}>
              <External href={c.url}>
                #{c.case_id} · {c.title}
              </External>
              <p>
                {match?.coverage} ·{' '}
                {match?.justification ?? 'Sem análise individual'}
              </p>
              <details>
                <summary>Conteúdo do teste</summary>
                <p>{c.content}</p>
              </details>
              <p>{match?.coverage_gaps.join(' · ')}</p>
            </section>
          );
        })}
      </details>
    </>
  );
}

function percent(n: number | null) {
  return n === null
    ? 'sem referência'
    : (100 * n).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + '%';
}
function Benchmark() {
  const stats = useQuery({
    queryKey: ['scenario-benchmark'],
    queryFn: ({ signal }) => benchmark(signal),
  });
  return (
    <details>
      <summary>Benchmark do projeto</summary>
      {stats.isPending ? (
        <p>Calculando…</p>
      ) : stats.isError ? (
        <button onClick={() => stats.refetch()}>Recarregar métricas</button>
      ) : !stats.data.length ? (
        <p>Ainda não há cenários revisados.</p>
      ) : (
        <>
          <p>
            Resultados históricos por versão. As amostras podem variar.
            Referências inconclusivas ficam fora do cálculo.
          </p>
          {stats.data.map((group, i) => (
            <section key={i}>
              <strong>
                {group.model} · {group.embedding_model} · {group.prompt_version}
              </strong>
              <p>
                {group.samples} revisões · {group.mean_seconds.toFixed(1)} s por
                cenário
              </p>
              {(['requirements', 'tests'] as const).map((kind) => {
                const m = group[kind];
                return (
                  <p key={kind}>
                    {kind === 'tests' ? 'Testes' : 'Requisitos'} · Acerto{' '}
                    {percent(m.accuracy)} ({m.labeled} classificados) ·
                    Recuperação {percent(m.recall)} ({m.expected} IDs) · Falsas
                    ausências {m.false_gaps} · Coberturas totais indevidas{' '}
                    {m.false_coverage}
                  </p>
                );
              })}
            </section>
          ))}
        </>
      )}
    </details>
  );
}

export function Scenarios({ id, ticket }: { id: number; ticket: string }) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ['scenarios', id],
    queryFn: ({ signal }) => scenarios(id, signal),
    retry: false,
  });
  const run = useMutation({
    mutationFn: () => analyzeScenarios(id),
    onSuccess: (report) => {
      client.setQueryData<ScenarioData>(['scenarios', id], (old) => ({
        report,
        reviews: old?.reviews ?? {},
      }));
    },
  });
  if (query.isPending) return <p role="status">Consultando cenários…</p>;
  if (query.isError)
    return <button onClick={() => query.refetch()}>Recarregar cenários</button>;
  const { report, reviews } = query.data;
  return (
    <div className="stack scenario">
      <h3>Rastreabilidade do ticket #{ticket}</h3>
      <p>
        Confira cada comportamento nos requisitos e nos testes. As sugestões
        indicam hipóteses para revisão. A análise não verifica execuções nem
        altera o DevOps.
      </p>
      {!report ? (
        <>
          <button disabled={run.isPending} onClick={() => run.mutate()}>
            {run.isPending ? 'Analisando cenários…' : 'Analisar cenários'}
          </button>
          {run.isError && (
            <p role="alert">
              Não foi possível analisar. Confira os índices e tente novamente.
            </p>
          )}
        </>
      ) : (
        <>
          <small>
            {report.project} · {report.model} · {report.prompt_version}
          </small>
          {report.links === null ? (
            <p className="notice">
              Consulta de vínculos indisponível. Os vínculos formais permanecem
              desconhecidos.
            </p>
          ) : (
            <details>
              <summary>
                Relações do DevOps entre os itens consultados (
                {report.links.length})
              </summary>
              {report.links.map((l, i) => (
                <p key={i}>
                  #{l.source_id}{' '}
                  {l.relation === 'System.LinkTypes.Related'
                    ? 'relacionado a'
                    : 'testado por'}{' '}
                  #{l.target_id}
                </p>
              ))}
            </details>
          )}
          {report.results.map((result, index) => (
            <article className="evidence stack" key={index}>
              <h3>
                {index + 1}. {result.scenario.behavior}
              </h3>
              <blockquote>{result.scenario.source}</blockquote>
              <Evidence result={result} />
              <Feedback id={id} index={index} review={reviews[index]} />
            </article>
          ))}
        </>
      )}
      <Benchmark />
    </div>
  );
}
