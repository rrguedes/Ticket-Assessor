import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  configure,
  type Policy,
  type Source,
  type Mode,
} from '../../services/knowledge';

export const names = {
  all: 'Todas as fontes',
  requirements: 'Requisitos',
  tests: 'Casos de teste',
  defects: 'Defeitos',
  documents: 'Documentos PDF',
  glossary: 'Glossário',
};
export function ModeSelector({
  mode,
  change,
  label,
}: {
  mode: Mode;
  change: (m: Mode) => void;
  label: string;
}) {
  return (
    <select
      aria-label={label}
      value={mode}
      onChange={(e) => change(e.target.value as Mode)}
    >
      <option value="incremental">Incremental</option>
      <option value="full">Completa</option>
    </select>
  );
}
export function Settings({ policy }: { policy: Policy }) {
  const client = useQueryClient();
  const [p, set] = useState(policy);
  const [suites, edit] = useState(Object.entries(policy.suites));
  const save = useMutation({
    mutationFn: configure,
    onSuccess: () => client.invalidateQueries({ queryKey: ['knowledge'] }),
  });
  const duplicate =
    new Set(suites.map(([k]) => k.trim())).size !== suites.length;
  return (
    <details className="evidence">
      <summary>Fontes e agendamento</summary>
      <form
        className="stack scenario-form"
        onChange={() => save.reset()}
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate({
            ...p,
            suites: Object.fromEntries(
              suites.map(([k, v]) => [k.trim(), v.trim()]),
            ),
          });
        }}
      >
        <fieldset className="stack" disabled={save.isPending}>
          <legend>Fontes incluídas na sincronização do projeto</legend>
          <div className="row">
            {(
              ['requirements', 'tests', 'defects', 'documents'] as Source[]
            ).map((s) => (
              <label className="kb-check" key={s}>
                <input
                  type="checkbox"
                  checked={p.sources.includes(s)}
                  onChange={(e) =>
                    set({
                      ...p,
                      sources: e.target.checked
                        ? [...p.sources, s]
                        : p.sources.filter((x) => x !== s),
                    })
                  }
                />
                {names[s]}
              </label>
            ))}
          </div>
          <label className="kb-check">
            <input
              type="checkbox"
              checked={p.discover_after_sync}
              onChange={(e) =>
                set({ ...p, discover_after_sync: e.target.checked })
              }
            />
            Propor até 5 termos no glossário após sincronizar
          </label>
          <small>
            As propostas aguardam revisão humana. A extração utiliza o modelo
            configurado.
          </small>
          <div className="scenario-fields">
            <label>
              Intervalo em horas (0 desativa)
              <input
                type="number"
                min={0}
                max={8760}
                required
                value={p.interval_hours}
                onChange={(e) =>
                  set({ ...p, interval_hours: Number(e.target.value) })
                }
              />
            </label>
            <label>
              Modo agendado
              <ModeSelector
                mode={p.schedule_mode}
                label="Modo agendado"
                change={(schedule_mode) => set({ ...p, schedule_mode })}
              />
            </label>
            <label>
              Alertar após quantas horas
              <input
                type="number"
                min={1}
                max={8760}
                required
                value={p.stale_hours}
                onChange={(e) =>
                  set({ ...p, stale_hours: Number(e.target.value) })
                }
              />
            </label>
          </div>
          {p.sources.includes('tests') && (
            <>
              <label>
                ID do plano de testes
                <input
                  required
                  type="number"
                  min={1}
                  value={p.plan_id ?? ''}
                  onChange={(e) =>
                    set({ ...p, plan_id: Number(e.target.value) || null })
                  }
                />
              </label>
              {suites.map(([product, suite], index) => (
                <div key={index} className="scenario-fields">
                  <label>
                    Produto
                    <input
                      required
                      value={product}
                      onChange={(e) =>
                        edit(
                          suites.map((pair, i) =>
                            i === index ? [e.target.value, suite] : pair,
                          ),
                        )
                      }
                    />
                  </label>
                  <label>
                    Suíte no DevOps
                    <input
                      required
                      value={suite}
                      onChange={(e) =>
                        edit(
                          suites.map((pair, i) =>
                            i === index ? [product, e.target.value] : pair,
                          ),
                        )
                      }
                    />
                  </label>
                  <button
                    type="button"
                    onClick={() => edit(suites.filter((_, i) => i !== index))}
                  >
                    Remover suíte
                  </button>
                </div>
              ))}
              <button type="button" onClick={() => edit([...suites, ['', '']])}>
                Adicionar suíte
              </button>
              {duplicate && (
                <p role="alert">Use um produto diferente por suíte.</p>
              )}
            </>
          )}
        </fieldset>
        <small>
          As alterações valem para as próximas tarefas. Ao trocar o plano,
          execute uma carga completa.
        </small>
        <button
          disabled={
            save.isPending ||
            !p.sources.length ||
            duplicate ||
            (p.sources.includes('tests') && !suites.length)
          }
        >
          Salvar configuração
        </button>
        {save.isSuccess && <p role="status">Configuração salva.</p>}
        {save.isError && <p role="alert">{save.error.message}</p>}
      </form>
    </details>
  );
}
