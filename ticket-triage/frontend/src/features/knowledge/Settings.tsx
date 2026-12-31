import { t as tr } from "../../i18n";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  configure,
  type Policy,
  type Source,
  type Mode,
} from "../../services/knowledge";

export const names = {
  get all() {
    return tr("ui.allSources");
  },
  get requirements() {
    return tr("ui.requirements");
  },
  get tests() {
    return tr("ui.testCases");
  },
  get defects() {
    return tr("ui.defects");
  },
  get documents() {
    return tr("ui.pdfDocuments");
  },
  get glossary() {
    return tr("ui.glossary");
  },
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
      <option value="full">{tr("ui.fullAlt")}</option>
    </select>
  );
}
export function Settings({ policy }: { policy: Policy }) {
  const client = useQueryClient();
  const [p, set] = useState(policy);
  const [suites, edit] = useState(Object.entries(policy.suites));
  const save = useMutation({
    mutationFn: configure,
    onSuccess: () => client.invalidateQueries({ queryKey: ["knowledge"] }),
  });
  const duplicate =
    new Set(suites.map(([k]) => k.trim())).size !== suites.length;
  return (
    <details className="evidence">
      <summary>{tr("ui.sourcesAndScheduling")}</summary>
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
          <legend>{tr("ui.sourcesIncludedInProjectSync")}</legend>
          <div className="row">
            {(
              ["requirements", "tests", "defects", "documents"] as Source[]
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
            {tr("ui.suggestUpTo5GlossaryTermsAfter")}
          </label>
          <small>{tr("ui.proposalsRequireHumanReviewExtractionUsesThe")}</small>
          <div className="scenario-fields">
            <label>
              {tr("ui.intervalInHours0Disables")}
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
              {tr("ui.scheduledMode")}
              <ModeSelector
                mode={p.schedule_mode}
                label={tr("ui.scheduledMode")}
                change={(schedule_mode) => set({ ...p, schedule_mode })}
              />
            </label>
            <label>
              {tr("ui.alertAfterHowManyHours")}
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
          {p.sources.includes("tests") && (
            <>
              <label>
                {tr("ui.testPlanID")}
                <input
                  required
                  type="number"
                  min={1}
                  value={p.plan_id ?? ""}
                  onChange={(e) =>
                    set({ ...p, plan_id: Number(e.target.value) || null })
                  }
                />
              </label>
              {suites.map(([product, suite], index) => (
                <div key={index} className="scenario-fields">
                  <label>
                    {tr("ui.product")}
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
                    {tr("ui.devopsSuite")}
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
                    {tr("ui.removeSuite")}
                  </button>
                </div>
              ))}
              <button type="button" onClick={() => edit([...suites, ["", ""]])}>
                {tr("ui.addSuite")}
              </button>
              {duplicate && (
                <p role="alert">{tr("ui.useADifferentProductForEachSuite")}</p>
              )}
            </>
          )}
        </fieldset>
        <small>{tr("ui.changesApplyToFutureTasksRunA")}</small>
        <button
          disabled={
            save.isPending ||
            !p.sources.length ||
            duplicate ||
            (p.sources.includes("tests") && !suites.length)
          }
        >
          {tr("ui.saveSettings")}
        </button>
        {save.isSuccess && <p role="status">{tr("ui.settingsSaved")}</p>}
        {save.isError && <p role="alert">{save.error.message}</p>}
      </form>
    </details>
  );
}
