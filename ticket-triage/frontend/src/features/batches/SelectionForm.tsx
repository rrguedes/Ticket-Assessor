import { t as tr } from "../../i18n";
import { BatchPlan, modes } from "./Plan";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { checks, enqueue, preview } from "../../services/batches";

import { SearchFilters } from "./SearchFilters";
export function SelectionForm({ refresh }: { refresh: () => void }) {
  const [mode, setMode] = useState<keyof typeof modes>("incremental");
  const [production, setProduction] = useState(false);
  const purpose = production ? "production" : "evaluation";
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
      <h2>{tr("ui.selectTickets")}</h2>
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
      {search.data && !items.length && <p>{tr("ui.noTicketsFound")}</p>}
      {!!items.length && (
        <>
          <div className="row between">
            <strong>
              {ids.length} {tr("ui.of")} {items.length} {tr("ui.chosen")}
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
                ? tr("ui.deselectAll")
                : tr("ui.selectAll")}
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
                  #{t.id} · {t.title}{" "}
                  <small>
                    {t.type} · {t.state}
                  </small>
                </span>
              </label>
            ))}
          </div>
          <label>
            {tr("ui.purpose")}
            <select
              disabled={busy}
              value={purpose}
              onChange={(e) => setProduction(e.target.value === "production")}
            >
              <option value="evaluation">{tr("ui.qualityAssessment")}</option>
              <option value="production">{tr("ui.productionAudit")}</option>
            </select>
          </label>
          {production ? (
            <p>{tr("ui.forEligibleDefectsComparesTheProductionField")}</p>
          ) : (
            <>
              <strong>{tr("ui.ticketQualityAndOptionalChecks")}</strong>
              <div className="kb-grid">
                {(Object.keys(checks) as (keyof typeof checks)[]).map((key) => (
                  <label className="kb-check" key={key}>
                    <input
                      disabled={
                        busy ||
                        (options.check_scenarios &&
                          (key === "check_requirements" ||
                            key === "check_test_cases"))
                      }
                      type="checkbox"
                      checked={options[key]}
                      onChange={(e) =>
                        setOptions({
                          ...options,
                          [key]: e.target.checked,
                          ...(key === "check_scenarios" && e.target.checked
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
            {tr("ui.runMode")}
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
        <p role="status">
          {tr("ui.batch")}
          {start.data.id} {tr("ui.queuedMessage")}
        </p>
      )}
    </section>
  );
}
