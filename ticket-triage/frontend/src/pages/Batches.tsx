import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { modes } from '../features/batches/Plan';
import { Link } from 'react-router-dom';
import { SelectionForm } from '../features/batches/SelectionForm';
import { list, control } from '../services/batches';

const labels: Record<string, string> = {
  queued: 'Na fila',
  running: 'Em execução',
  paused: 'Pausado',
  pausing: 'Pausa solicitada',
  cancelling: 'Cancelamento solicitado',
  cancelled: 'Cancelado',
  partial: 'Concluído com falhas',
  failed: 'Falhou',
  succeeded: 'Concluído',
};
export default function Batches() {
  const client = useQueryClient();
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ['batches'] });
  };
  const jobs = useQuery({
    queryKey: ['batches'],
    queryFn: ({ signal }) => list(signal),
    refetchInterval: (q) =>
      q.state.data?.some((j) =>
        ['running', 'queued', 'pausing', 'cancelling'].includes(j.status),
      )
        ? 3000
        : 30000,
  });
  const change = useMutation({
    mutationFn: ({ id, action }: { id: number; action: string }) =>
      control(id, action),
    onSettled: refresh,
  });
  return (
    <div className="stack kb">
      <h1>Análise em lote</h1>
      <p>
        O servidor processa um ticket por vez. Pausar ou cancelar preserva os
        resultados e aguarda o ticket atual.
      </p>
      <SelectionForm refresh={refresh} />
      <div className="row between">
        <h2>Execuções</h2>
        <button onClick={refresh}>Atualizar lotes</button>
      </div>
      {jobs.isPending && <p>Carregando lotes…</p>}
      {jobs.error && <p role="alert">{jobs.error.message}</p>}
      {change.error && <p role="alert">{change.error.message}</p>}
      {jobs.data?.length === 0 && <p>Nenhum lote iniciado.</p>}
      {jobs.data?.map((j) => {
        const done = Object.values(j.results);
        const failed = done.filter((r) => r.error).length;
        const button = (action: string, title: string) => (
          <button
            disabled={change.isPending}
            onClick={() => {
              if (
                action !== 'cancel' ||
                window.confirm('Cancelar o restante deste lote?')
              )
                change.mutate({ id: j.id, action });
            }}
          >
            {title}
          </button>
        );
        return (
          <article className="stack evidence" key={j.id}>
            <div className="row between">
              <strong>
                Lote #{j.id} · {modes[j.payload.mode]} ·{' '}
                {new Date(j.created_at).toLocaleString('pt-BR')}
              </strong>
              <span role="status">{labels[j.status]}</span>
            </div>
            <progress
              aria-label={'Progresso do lote ' + j.id}
              max={100}
              value={j.progress}
            />
            <span>
              {done.length} de {j.payload.ids.length} processados · {failed}{' '}
              falhas {j.stage && '· Avaliando #' + j.stage}
            </span>
            <div className="row">
              {['queued', 'running'].includes(j.status) &&
                button('pause', 'Pausar')}
              {j.status === 'paused' && button('resume', 'Retomar')}
              {['queued', 'running', 'paused', 'pausing'].includes(j.status) &&
                button('cancel', 'Cancelar lote')}
              {['failed', 'partial'].includes(j.status) &&
                button('retry', 'Reprocessar falhas')}
            </div>
            <Link
              to={
                '/reports?batch=' +
                j.id +
                '&dataset=' +
                (j.payload.purpose ?? 'evaluation')
              }
            >
              Ver relatório do lote #{j.id}
            </Link>
            <details>
              <summary>Tickets e resultados</summary>
              <div className="batch-list">
                {j.payload.ids.map((id) => {
                  const r = j.results[id];
                  return (
                    <p key={id}>
                      {r?.audit_id ? (
                        '#' +
                        id +
                        (r.reused ? ' · Auditoria reutilizada' : ' · Auditado')
                      ) : r?.skipped ? (
                        '#' + id + ' · Fora do modo selecionado'
                      ) : r?.evaluation_id ? (
                        <Link to={'/history/' + id + '/' + r.evaluation_id}>
                          #{id} ·{' '}
                          {r.reused
                            ? 'Reutilizada'
                            : r.error
                              ? 'Incompleta'
                              : 'Abrir avaliação'}
                        </Link>
                      ) : (
                        '#' +
                        id +
                        ' · ' +
                        (r?.error ??
                          (j.stage === String(id)
                            ? 'Em análise'
                            : j.status === 'cancelled'
                              ? 'Cancelado'
                              : 'Pendente'))
                      )}
                    </p>
                  );
                })}
              </div>
            </details>
          </article>
        );
      })}
    </div>
  );
}
