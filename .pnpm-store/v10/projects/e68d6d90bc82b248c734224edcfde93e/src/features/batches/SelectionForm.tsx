import { BatchPlan, modes } from './Plan';
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { checks, enqueue, preview } from '../../services/batches';

import { SearchFilters } from './SearchFilters';
export function SelectionForm({ refresh }: { refresh: () => void }) {
  const [mode, setMode] = useState<keyof typeof modes>('incremental');
  const [production, setProduction] = useState(false);
  const purpose = production ? 'production' : 'evaluation';
  const [ids, setIds] = useState<number[]>([]);
  const [options, setOptions] = useState({
    check_scenarios: false,
    check_requirements: true,
    check_test_cases: true,
    check_existing_defects: false,
    check_documents: false,
  });
  const search = useMutation({
    mutationFn: preview,
    onSuccess: (items) => setIds(items.map((t) => t.id)),
  });
  const start = useMutation({
    mutationFn: enqueue,
    onSuccess: () => {
      search.reset();
      setIds([]);
      refresh();
    },
  });
  const items = search.data ?? [];
  const busy = search.isPending || start.isPending;
  return (
    <section className="stack evidence scenario-form">
      <h2>Selecionar tickets</h2>
      <SearchFilters
        busy={busy}
        searching={search.isPending}
        reset={() => {
          search.reset();
          start.reset();
        }}
        submit={(data) => {
          start.reset();
          search.mutate(data);
        }}
      />
      {search.error && <p role="alert">{search.error.message}</p>}
      {search.data && !items.length && <p>Nenhum ticket encontrado.</p>}
      {!!items.length && (
        <>
          <div className="row between">
            <strong>
              {ids.length} de {items.length} selecionados
            </strong>
            <button
              disabled={busy}
              onClick={() =>
                setIds(
                  ids.length === items.length ? [] : items.map((t) => t.id),
                )
              }
            >
              {ids.length === items.length
                ? 'Desmarcar todos'
                : 'Selecionar todos'}
            </button>
          </div>
          <div className="batch-list stack">
            {items.map((t) => (
              <label key={t.id} className="kb-check">
                <input
                  type="checkbox"
                  disabled={busy}
                  checked={ids.includes(t.id)}
                  onChange={(e) =>
                    setIds(
                      e.target.checked
                        ? [...ids, t.id]
                        : ids.filter((i) => i !== t.id),
                    )
                  }
                />
                <span>
                  #{t.id} · {t.title}{' '}
                  <small>
                    {t.type} · {t.state}
                  </small>
                </span>
              </label>
            ))}
          </div>
          <label>
            Finalidade
            <select
              disabled={busy}
              value={purpose}
              onChange={(e) => setProduction(e.target.value === 'production')}
            >
              <option value="evaluation">Avaliação de qualidade</option>
              <option value="production">Auditoria de produção</option>
            </select>
          </label>
          {production ? (
            <p>
              Para defeitos elegíveis. Compara o campo de produção com a
              descrição, sem gerar nota ou alterar o Azure.
            </p>
          ) : (
            <>
              <strong>Qualidade do ticket e consultas opcionais</strong>
              <div className="kb-grid">
                {(Object.keys(checks) as (keyof typeof checks)[]).map((key) => (
                  <label className="kb-check" key={key}>
                    <input
                      disabled={
                        busy ||
                        (options.check_scenarios &&
                          (key === 'check_requirements' ||
                            key === 'check_test_cases'))
                      }
                      type="checkbox"
                      checked={options[key]}
                      onChange={(e) =>
                        setOptions({
                          ...options,
                          [key]: e.target.checked,
                          ...(key === 'check_scenarios' && e.target.checked
                            ? {
                                check_requirements: true,
                                check_test_cases: true,
                              }
                            : {}),
                        })
                      }
                    />
                    {checks[key]}
                  </label>
                ))}
              </div>
            </>
          )}
          <label>
            Modo de execução
            <select
              value={mode}
              disabled={busy}
              onChange={(e) => setMode(e.target.value as keyof typeof modes)}
            >
              {Object.entries(modes).map(([value, title]) => (
                <option key={value} value={value}>
                  {title}
                </option>
              ))}
            </select>
          </label>
          <BatchPlan
            selection={{ ids, mode, purpose, checks: options }}
            busy={busy}
            start={() => start.mutate({ ids, mode, purpose, checks: options })}
          />
        </>
      )}
      {start.error && <p role="alert">{start.error.message}</p>}
      {start.data && (
        <p role="status">Lote #{start.data.id} adicionado à fila.</p>
      )}
    </section>
  );
}
