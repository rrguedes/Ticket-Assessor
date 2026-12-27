import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  plan,
  type Selection,
  type Decision,
  checks,
} from '../../services/batches';
import type { Check, Evaluation } from '../../types';

const names: Record<string, string> = {
  quality: 'Qualidade',
  production: 'Produção',
  ...Object.fromEntries(
    Object.entries(checks).map(([key, value]) => [key.slice(6), value]),
  ),
};
const status = {
  pending: 'Pendente',
  current: 'Atualizada',
  stale: 'Desatualizada',
};
export const modes = {
  incremental: 'Incremental',
  full: 'Completa',
  pending: 'Somente pendentes',
  stale: 'Somente desatualizadas',
};

function Reasons({ reasons }: { reasons: Record<string, string> }) {
  return (
    <>
      {Object.entries(reasons).map(([key, value]) => (
        <p key={key}>
          {names[key]} · {value}
        </p>
      ))}
    </>
  );
}
function DecisionRow({ item }: { item: Decision }) {
  return (
    <div>
      <strong>
        #{item.ticket_id} · {status[item.status]}
      </strong>
      {item.evaluation_id && (
        <>
          {' '}
          ·{' '}
          <Link to={'/history/' + item.ticket_id + '/' + item.evaluation_id}>
            Ver avaliação
          </Link>
        </>
      )}
      <Reasons reasons={item.reasons} />
      {!!item.reuse.length && (
        <p>Reutilizáveis · {item.reuse.map((k) => names[k]).join(', ')}</p>
      )}
    </div>
  );
}
function usePlan(selection: Selection, enabled: boolean) {
  return useQuery({
    queryKey: ['analysis-plan', selection],
    queryFn: ({ signal }) => plan(selection, signal),
    enabled,
    retry: false,
    refetchOnWindowFocus: false,
  });
}
export function BatchPlan({
  selection,
  busy,
  start,
}: {
  selection: Selection;
  busy: boolean;
  start: () => void;
}) {
  const query = usePlan(selection, selection.ids.length > 0);
  if (!selection.ids.length) return <p>Selecione pelo menos um ticket.</p>;
  const rows = query.data ?? [];
  const count = rows.filter((r) => r.execute).length;
  return (
    <>
      {query.isFetching ? (
        <p role="status">Verificando versões…</p>
      ) : query.error ? (
        <p role="alert">
          {query.error.message}{' '}
          <button onClick={() => query.refetch()}>Tentar novamente</button>
        </p>
      ) : (
        <div className="stack">
          <strong>
            {count} para avaliar · {rows.length - count} sem nova análise
          </strong>
          <span>
            {Object.entries(status)
              .map(
                ([key, label]) =>
                  label + ' · ' + rows.filter((r) => r.status === key).length,
              )
              .join(' / ')}
          </span>
          <details>
            <summary>Motivos por ticket</summary>
            <div className="batch-list stack">
              {rows.map((r) => (
                <DecisionRow key={r.ticket_id} item={r} />
              ))}
            </div>
          </details>
          <small>
            Estimativa pela revisão do Azure. A execução confere novamente o
            conteúdo e as versões.
          </small>
        </div>
      )}
      <div>
        <button
          className="primary"
          disabled={
            busy ||
            (selection.mode !== 'full' &&
              (query.isFetching || !!query.error || !count))
          }
          onClick={start}
        >
          {busy ? 'Enfileirando…' : 'Iniciar lote'}
        </button>
      </div>
    </>
  );
}
export function IndividualPlan({
  id,
  selected,
  update,
}: {
  id: string;
  selected: Check[];
  update: () => void;
}) {
  const query = usePlan(
    {
      ids: [Number(id)],
      mode: 'incremental',
      checks: {
        check_scenarios: false,
        check_requirements: selected.includes('requirements'),
        check_documents: selected.includes('documents'),
        check_test_cases:
          selected.includes('test_cases') ||
          selected.includes('additional_coverage'),
        check_existing_defects: selected.includes('existing_defects'),
      },
    },
    false,
  );
  if (!/^[1-9]\d*$/.test(id)) return null;
  return (
    <div className="stack">
      <div className="row">
        <button
          type="button"
          disabled={query.isFetching}
          onClick={() => query.refetch()}
        >
          {query.isFetching ? 'Consultando…' : 'Verificar validade'}
        </button>
        <button type="button" onClick={update}>
          Atualizar incrementalmente
        </button>
      </div>
      {query.error ? (
        <p role="alert">{query.error.message}</p>
      ) : (
        query.data?.[0] && <DecisionRow item={query.data[0]} />
      )}
    </div>
  );
}
export function Provenance({ item }: { item: Evaluation }) {
  const info = item.analysis_metadata;
  if (!info) return <small>Avaliação legada sem controle de versões.</small>;
  return (
    <details>
      <summary>
        {modes[info.mode]} · Revisão {info.revision ?? 'indisponível'} ·{' '}
        {info.reused.length} análises reutilizadas
      </summary>
      {info.previous_id && (
        <Link to={'/history/' + item.ticket_id + '/' + info.previous_id}>
          Avaliação anterior
        </Link>
      )}
      <Reasons reasons={info.reasons} />
      {!!info.reused.length && (
        <p>Reutilizadas · {info.reused.map((k) => names[k]).join(', ')}</p>
      )}
      {!!info.retryable.length && (
        <p>
          Reprocessamento necessário ·{' '}
          {info.retryable.map((k) => names[k]).join(', ')}
        </p>
      )}
    </details>
  );
}
