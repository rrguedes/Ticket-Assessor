import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { TermEditor } from '../features/glossary/TermEditor';
import { loadGlossary, changeGlossary, type Entry } from '../services/glossary';

const statuses: Record<Entry['status'], string> = {
  discovered: 'Descoberto',
  proposed: 'Proposto',
  approved: 'Aprovado',
  review: 'Em revisão',
  rejected: 'Rejeitado',
  obsolete: 'Obsoleto',
};
const sources: Record<string, string> = {
  test: 'Testes',
  requirement: 'Requisitos',
  pdf: 'PDF',
  defect: 'Defeitos',
};
export default function Glossary() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ['glossary'],
    queryFn: ({ signal }) => loadGlossary(signal),
  });
  const [editing, edit] = useState<Entry | 'new'>();
  const [search, filter] = useState('');
  const [status, select] = useState('');
  const [notice, setNotice] = useState('');
  const mutation = useMutation({
    mutationFn: changeGlossary,
    onSuccess: (rows, request) => {
      setNotice(
        request.kind === 'discover'
          ? rows.length
            ? rows.length + ' proposta(s) para revisar.'
            : 'Nenhum termo novo ou atualizado nas fontes.'
          : 'Alterações salvas.',
      );
      if (request.kind === 'discover' && request.term && rows.length)
        edit(rows[0]);
      else edit(undefined);
    },
    onSettled: () => client.invalidateQueries({ queryKey: ['glossary'] }),
  });
  if (query.isPending) return <p role="status">Carregando glossário…</p>;
  if (query.isError)
    return (
      <button onClick={() => query.refetch()}>Recarregar glossário</button>
    );
  const { project, entries } = query.data;
  const busy = mutation.isPending;
  const visible = entries.filter(
    (e) =>
      (!status || status === e.status) &&
      [
        e.term,
        e.scope === 'global' ? 'Global' : project,
        JSON.stringify(e.draft),
        JSON.stringify(e.published),
      ]
        .join(' ')
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  function open(entry: Entry | 'new' | undefined) {
    edit(entry);
    setNotice('');
    mutation.reset();
    window.scrollTo(0, 0);
  }
  return (
    <div className="stack scenario glossary">
      <h1>Glossário · {project}</h1>
      <p>
        As análises usam somente as versões aprovadas. O vocabulário do projeto
        tem prioridade sobre o global.
      </p>
      <div className="row">
        <strong>{entries.length} termos</strong>
        <span className="badge green">
          Publicados · {entries.filter((e) => e.published).length}
        </span>
        <span className="badge neutral">
          {
            entries.filter((e) =>
              ['discovered', 'proposed', 'review'].includes(e.status),
            ).length
          }{' '}
          para revisar
        </span>
      </div>
      {!editing && (
        <div className="row">
          <button disabled={busy} onClick={() => open('new')}>
            Novo termo
          </button>
          <button
            disabled={busy}
            onClick={() => {
              setNotice('');
              mutation.mutate({ kind: 'discover' });
            }}
          >
            Extrair até 5 termos com IA
          </button>
          <details>
            <summary>Importar JSON</summary>
            <p>
              Lista de até 200 propostas. Nenhum termo será aprovado na
              importação.
            </p>
            <input
              type="file"
              accept=".json"
              aria-label="Arquivo de termos"
              disabled={busy}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = '';
                if (!file) return;
                try {
                  if (file.size > 2000000) throw Error();
                  const terms = JSON.parse(await file.text());
                  if (!Array.isArray(terms)) throw Error();
                  mutation.mutate({ kind: 'create', terms });
                } catch {
                  setNotice('Confira o formato JSON e o limite de 2 MB.');
                }
              }}
            />
          </details>
        </div>
      )}
      {busy ? (
        <p role="status">Processando glossário…</p>
      ) : mutation.isError ? (
        <p role="alert">{mutation.error.message}</p>
      ) : (
        notice && <p role="status">{notice}</p>
      )}
      {editing ? (
        <TermEditor
          key={editing === 'new' ? 'new' : editing.revision}
          project={project}
          busy={busy}
          entry={editing === 'new' ? undefined : editing}
          cancel={() => open(undefined)}
          save={(change) => mutation.mutate(change)}
        />
      ) : (
        <>
          <div className="scenario-fields">
            <input
              className="search"
              placeholder="Pesquisar sigla, definição ou categoria"
              aria-label="Pesquisar glossário"
              value={search}
              onChange={(e) => filter(e.target.value)}
            />
            <select
              aria-label="Filtrar por estado"
              value={status}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">Todos os estados</option>
              {Object.entries(statuses).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {!visible.length && (
            <p>
              {entries.length
                ? 'Nenhum termo corresponde aos filtros.'
                : 'Cadastre o primeiro termo ou extraia propostas dos índices publicados.'}
            </p>
          )}
          {visible.map((e) => (
            <article key={e.id} className="stack evidence">
              <div className="row between">
                <h3>
                  {e.term} {e.draft.full_name && '· ' + e.draft.full_name}
                </h3>
                <span
                  className={
                    'badge ' + (e.status === 'approved' ? 'green' : 'neutral')
                  }
                >
                  {statuses[e.status]}
                </span>
              </div>
              <small>
                {e.scope === 'global' ? 'Global' : project} ·{' '}
                {e.draft.category || 'Sem categoria'}
              </small>
              <p>
                {e.draft.definition || 'Definição pendente de esclarecimento.'}
              </p>
              <div className="row between">
                <small>
                  {Object.entries(e.counts)
                    .map(([k, n]) => sources[k] + ' ' + n)
                    .join(' · ')}
                </small>
                <button
                  disabled={busy}
                  aria-label={'Revisar ' + e.term}
                  onClick={() => open(e)}
                >
                  Revisar termo
                </button>
              </div>
            </article>
          ))}
        </>
      )}
    </div>
  );
}
