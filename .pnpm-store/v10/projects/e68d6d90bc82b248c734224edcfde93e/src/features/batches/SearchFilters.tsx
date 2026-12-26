import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { filterOptions } from '../../services/batches';

type ChoiceProps = {
  title: string;
  values: string[];
  selected: string[];
  change: (values: string[]) => void;
};
function Choices({ title, values, selected, change }: ChoiceProps) {
  const [term, setTerm] = useState('');
  const shown = values.filter((v) =>
    v.toLowerCase().includes(term.trim().toLowerCase()),
  );
  return (
    <details className="batch-choices">
      <summary>
        {title} · {selected.join(', ') || 'Sem filtro'}
      </summary>
      <input
        aria-label={'Filtrar ' + title}
        placeholder="Pesquisar ou digitar valor"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') e.preventDefault();
        }}
      />
      <div className="batch-list stack">
        {Array.from(new Set([...selected, ...shown])).map((v) => (
          <label key={v} className="kb-check">
            <input
              type="checkbox"
              checked={selected.includes(v)}
              onChange={(e) =>
                change(
                  e.target.checked
                    ? [...selected, v]
                    : selected.filter((s) => s !== v),
                )
              }
            />
            {v}
          </label>
        ))}
        {!shown.length && !term && <small>Digite um valor para incluir.</small>}
      </div>
      {term.trim() && !values.includes(term.trim()) && (
        <button
          type="button"
          onClick={() => {
            change([
              ...new Set([
                ...selected,
                ...term
                  .split(',')
                  .map((v) => v.trim())
                  .filter(Boolean),
              ]),
            ]);
            setTerm('');
          }}
        >
          Adicionar valor
        </button>
      )}
      {!!selected.length && (
        <button type="button" onClick={() => change([])}>
          Limpar {title.toLowerCase()}
        </button>
      )}
    </details>
  );
}

export function SearchFilters({
  busy,
  searching,
  reset,
  submit,
}: {
  busy: boolean;
  searching: boolean;
  reset: () => void;
  submit: (data: Record<string, unknown>) => void;
}) {
  const { data, isPending, isError } = useQuery({
    queryKey: ['batch-options'],
    queryFn: ({ signal }) => filterOptions(signal),
    staleTime: 300000,
    retry: false,
  });
  const [types, setTypes] = useState(['Bug']);
  const [states, setStates] = useState<string[]>([]);
  const [severity, setSeverity] = useState<string[]>([]);
  const [error, setError] = useState('');
  const names = Object.keys(data?.types ?? {}).sort();
  const statesFor = (selected: string[]) =>
    Array.from(
      new Set(
        (selected.length ? selected : names).flatMap(
          (t) => data?.types[t] ?? [],
        ),
      ),
    );
  const clear = () => {
    reset();
    setError('');
  };
  return (
    <form
      className="stack"
      onChange={clear}
      onReset={() => {
        clear();
        setTypes([]);
        setStates([]);
        setSeverity([]);
      }}
      onSubmit={(e) => {
        e.preventDefault();
        const data: Record<string, unknown> = {};
        for (const [key, values] of Object.entries({
          types,
          states,
          severity,
        })) {
          const value = values.join(',');
          if (value.length > 255) {
            setError(
              'Reduza a seleção de tipos, estados ou severidades para até 255 caracteres por campo.',
            );
            return;
          }
          if (value) data[key] = value;
        }
        const fields = new FormData(e.currentTarget);
        const raw = String(fields.get('ids') ?? '').trim();
        if (raw) {
          const tokens = raw.split(/[,;\s]+/).filter(Boolean);
          const ids = Array.from(new Set(tokens.map(Number)));
          if (
            !ids.length ||
            ids.length > 500 ||
            tokens.some(
              (v) =>
                !/^\d+$/.test(v) || Number(v) < 1 || Number(v) > 2147483647,
            )
          ) {
            setError(
              'Informe até 500 IDs numéricos positivos, separados por espaços, vírgulas ou linhas.',
            );
            return;
          }
          data.ids = ids;
        }
        fields.forEach((v, k) => {
          const value = String(v).trim();
          if (k !== 'ids' && value)
            data[k] = k.endsWith('_days') ? Number(value) : value;
        });
        setError('');
        submit(data);
      }}
    >
      <fieldset disabled={busy} className="stack batch-fields">
        <legend>Classificação</legend>
        {isPending ? (
          <small role="status">Carregando opções do Azure DevOps…</small>
        ) : isError ||
          !names.length ||
          !data?.areas.length ||
          !data.iterations.length ? (
          <small role="status">
            Sugestões incompletas. Você pode preencher os filtros manualmente.
          </small>
        ) : null}
        <div className="batch-grid">
          <Choices
            title="Tipos"
            values={names}
            selected={types}
            change={(next) => {
              clear();
              setTypes(next);
              const available = statesFor(next);
              if (available.length)
                setStates(states.filter((v) => available.includes(v)));
            }}
          />
          <Choices
            title="Estados"
            values={statesFor(types)}
            selected={states}
            change={(v) => {
              clear();
              setStates(v);
            }}
          />
          <Choices
            title="Severidades"
            values={data?.severities ?? []}
            selected={severity}
            change={(v) => {
              clear();
              setSeverity(v);
            }}
          />
        </div>
        <div className="kb-grid">
          <label>
            Área
            <input
              name="area"
              list="areas"
              placeholder="Pesquisar caminho da área"
              maxLength={255}
            />
          </label>
          <datalist id="areas">
            {data?.areas.map((v) => (
              <option key={v} value={v} />
            ))}
          </datalist>
          <label>
            Iteração
            <input
              name="iteration"
              list="iterations"
              placeholder="Pesquisar sprint ou iteração"
              maxLength={255}
            />
          </label>
          <datalist id="iterations">
            {data?.iterations.map((v) => (
              <option key={v} value={v} />
            ))}
          </datalist>
          <label>
            Responsável
            <input
              name="assigned_to"
              placeholder="Nome ou e-mail"
              maxLength={255}
            />
          </label>
          <label>
            Tag
            <input name="tag" placeholder="Nome da tag" maxLength={255} />
          </label>
        </div>
      </fieldset>
      <fieldset disabled={busy} className="stack batch-fields">
        <legend>Período e tickets</legend>
        <div className="kb-grid">
          {['created_days', 'changed_days'].map((key, i) => (
            <label key={key}>
              {i ? 'Alterados nos últimos dias' : 'Criados nos últimos dias'}
              <input
                type="number"
                min={1}
                max={36500}
                list="days"
                name={key}
                placeholder="Sem limite"
              />
            </label>
          ))}
          <datalist id="days">
            {[7, 15, 30, 60, 90, 180].map((n) => (
              <option value={n} key={n} />
            ))}
          </datalist>
        </div>
        <label>
          IDs específicos
          <textarea
            rows={2}
            name="ids"
            placeholder="Cole até 500 IDs separados por vírgulas, espaços ou linhas"
          />
        </label>
        <small>
          Os IDs também respeitam os demais filtros. Para buscar somente por ID,
          limpe os filtros antes de colar.
        </small>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      <div className="row">
        <button className="primary" disabled={busy}>
          {searching ? 'Buscando…' : 'Buscar tickets'}
        </button>
        <button type="reset" disabled={busy}>
          Limpar filtros
        </button>
      </div>
    </form>
  );
}
