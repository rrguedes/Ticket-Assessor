import { useState } from 'react';
import type {
  Entry,
  Definition,
  changeGlossary,
} from '../../services/glossary';

type Props = {
  entry?: Entry;
  project: string;
  busy: boolean;
  cancel: () => void;
  save: (change: Parameters<typeof changeGlossary>[0]) => void;
};
function list(text: string) {
  return [
    ...new Set(
      text
        .split(';')
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  ];
}
const confidence: Record<string, string> = {
  low: 'Baixa',
  medium: 'Média',
  high: 'Alta',
};
export function TermEditor({ entry, project, busy, cancel, save }: Props) {
  const [approve, setApprove] = useState(false);
  const initial = entry?.draft;
  return (
    <form
      className="stack evidence scenario-form"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const field = (key: string) => String(data.get(key) ?? '').trim();
        const draft: Definition = {
          definition: field('definition'),
          category: field('category'),
          full_name: field('full_name'),
          aliases: list(field('aliases')),
          translations: list(field('translations')),
          related: list(field('related')),
          reference: field('reference'),
        };
        if (!entry) {
          save({
            kind: 'create',
            terms: [
              {
                term: field('term'),
                scope: field('scope') === 'global' ? 'global' : 'project',
                draft,
              },
            ],
          });
          return;
        }
        const action =
          (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') ??
          'edit';
        save({
          kind: 'decision',
          id: entry.id,
          revision: entry.revision,
          draft,
          action:
            action === 'approve' && approve
              ? 'approve'
              : action === 'reject'
                ? 'reject'
                : action === 'retire'
                  ? 'retire'
                  : 'edit',
        });
      }}
    >
      <div className="row between">
        <h2>{entry ? entry.term : 'Novo termo'}</h2>
        <button type="button" onClick={cancel} disabled={busy}>
          Fechar
        </button>
      </div>
      {entry ? (
        <small>
          {entry.scope === 'global' ? 'Global' : project} · Revisão{' '}
          {entry.revision}
        </small>
      ) : (
        <div className="scenario-fields">
          <label>
            Termo ou sigla
            <input name="term" required minLength={2} maxLength={120} />
          </label>
          <label>
            Escopo
            <select name="scope">
              <option value="project">{project}</option>
              <option value="global">Global</option>
            </select>
          </label>
        </div>
      )}
      {entry?.published && (
        <details open>
          <summary>Versão em uso</summary>
          <p>{entry.published.full_name}</p>
          <p>{entry.published.definition}</p>
          <p>
            {[...entry.published.aliases, ...entry.published.translations].join(
              ' · ',
            )}
          </p>
        </details>
      )}
      {entry?.confidence && (
        <p className="notice">
          Confiança declarada pela IA · {confidence[entry.confidence]}
          <br />
          {entry.uncertainty}
        </p>
      )}
      {entry && entry.evidence.length > 0 && (
        <details>
          <summary>Fontes e exemplos ({entry.evidence.length})</summary>
          {entry.evidence.map((e) => (
            <section key={e.source}>
              <strong>{e.source}</strong>
              <blockquote>{e.excerpt}</blockquote>
            </section>
          ))}
        </details>
      )}
      <fieldset
        className="stack"
        disabled={busy}
        onChange={() => setApprove(false)}
      >
        <div className="scenario-fields">
          <label>
            Nome completo
            <input
              name="full_name"
              defaultValue={initial?.full_name}
              maxLength={250}
            />
          </label>
          <label>
            Categoria
            <input
              name="category"
              defaultValue={initial?.category}
              maxLength={100}
            />
          </label>
        </div>
        <label>
          Definição
          <textarea
            name="definition"
            defaultValue={initial?.definition}
            rows={4}
            maxLength={1500}
            required={approve}
          />
        </label>
        <small>
          Separe itens com ponto e vírgula. Apenas sinônimos e traduções
          equivalentes expandem as buscas.
        </small>
        {(
          [
            ['aliases', 'Sinônimos'],
            ['translations', 'Traduções'],
            ['related', 'Termos relacionados'],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            {label}
            <input name={key} defaultValue={initial?.[key].join('; ')} />
          </label>
        ))}
        <label>
          Referência para validação
          <input
            name="reference"
            defaultValue={initial?.reference}
            maxLength={500}
          />
        </label>
      </fieldset>
      {approve && (
        <p className="notice">
          Confirme que revisou as fontes e a definição. A publicação será usada
          nas próximas análises{' '}
          {entry?.scope === 'global'
            ? 'de todos os projetos desta organização'
            : 'deste projeto'}
          .
        </p>
      )}
      <div className="row">
        <button type="submit" value="edit" disabled={busy}>
          Salvar proposta
        </button>
        {entry && (
          <>
            {approve ? (
              <button
                className="primary"
                type="submit"
                value="approve"
                disabled={busy}
              >
                Confirmar publicação
              </button>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={(e) => {
                  e.preventDefault();
                  setApprove(true);
                }}
              >
                Aprovar
              </button>
            )}
            {['proposed', 'review', 'discovered'].includes(entry.status) && (
              <button
                type="submit"
                value="reject"
                disabled={busy}
                formNoValidate
              >
                Rejeitar proposta
              </button>
            )}
            {entry.published && (
              <button
                type="submit"
                value="retire"
                formNoValidate
                disabled={busy}
                onClick={(e) => {
                  if (!confirm('Retirar este termo das próximas análises?'))
                    e.preventDefault();
                }}
              >
                Marcar obsoleto
              </button>
            )}
            {entry.scope === 'project' &&
              !['obsolete', 'rejected'].includes(entry.status) && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    if (
                      confirm(
                        'Substituir a proposta por uma nova análise das fontes? A versão aprovada continuará ativa.',
                      )
                    )
                      save({ kind: 'discover', term: entry.term });
                  }}
                >
                  Reanalisar fontes
                </button>
              )}
          </>
        )}
      </div>
    </form>
  );
}
