import { t as tr } from "../i18n";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import { download, readReport, type Filters } from "../services/reports";
import { list } from "../services/batches";
import { Trend } from "../features/reports/Trend";
import { ReportTable, label, show } from "../features/reports/ReportTable";

export default function Reports() {
  const [params] = useSearchParams();
  const initial: Filters = {
    dataset:
      params.get("dataset") === "production" ? "production" : "evaluation",
    batch: Number(params.get("batch")) || undefined,
    perspective: params.has("history") ? "history" : "current",
    period: "month",
    filters: {},
  };
  const [filters, set] = useState(initial);
  const [tab, select] = useState("");
  const production = filters.dataset === "production";
  const jobs = useQuery({
    queryKey: ["batches"],
    queryFn: ({ signal }) => list(signal),
  });
  const result = useQuery({
    queryKey: ["reports", filters],
    queryFn: ({ signal }) => readReport(filters, signal),
    retry: false,
  });
  const save = useMutation({ mutationFn: download });
  const data = result.data;
  const tables = data?.tables ?? {};
  const active = tab in tables ? tab : production ? "escapes" : "coverage";
  const choices: Record<string, string[]> = {
    ...data?.choices,
    ...(production
      ? { issue: ["Divergência"] }
      : {
          band: ["0-5", "5-7", "7-9", "9-11"],
          trace: ["Vínculo ausente", "Formal", "Indisponível", "Sem par"],
          gaps: ["Com lacunas"],
          issue: ["Falha técnica"],
        }),
  };
  const summary = tables.summary?.[0];
  return (
    <div className="stack kb reports">
      <div className="row between">
        <h1>{tr("ui.reports")}</h1>
        <Link to="/batches">{tr("ui.analyzeTickets")}</Link>
      </div>
      <div className="row">
        {(["evaluation", "production"] as const).map((d) => (
          <button
            key={d}
            aria-pressed={d === filters.dataset}
            onClick={() => {
              set({ ...filters, dataset: d, batch: undefined, filters: {} });
              select("");
            }}
          >
            {d === "production"
              ? tr("ui.productionEscapes")
              : tr("ui.qualityAndCoverage")}
          </button>
        ))}
      </div>
      <section className="stack evidence scenario-form">
        <strong>
          {data?.project} ·{" "}
          {production ? tr("ui.defectCreation") : tr("ui.evaluationDate")} (UTC)
        </strong>
        <div className="batch-grid">
          <label>
            {tr("ui.source")}
            <select
              value={filters.batch ?? ""}
              onChange={(e) =>
                set({
                  ...filters,
                  batch: Number(e.target.value) || undefined,
                  filters: {},
                })
              }
            >
              <option value="">{tr("ui.entireProject")}</option>
              {jobs.data
                ?.filter(
                  (j) =>
                    (j.payload.purpose ?? "evaluation") === filters.dataset,
                )
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    {tr("ui.batch")}
                    {j.id}
                  </option>
                ))}
            </select>
          </label>
          {!production && !filters.batch && (
            <label>
              {tr("ui.perspective")}
              <select
                value={filters.perspective}
                onChange={(e) =>
                  set({ ...filters, perspective: e.target.value })
                }
              >
                <option value="current">
                  {tr("ui.latestPerTicketInPeriod")}
                </option>
                <option value="history">{tr("ui.allEvaluations")}</option>
              </select>
            </label>
          )}
          <label>
            {tr("ui.from")}
            <input
              type="date"
              value={filters.start ?? ""}
              max={filters.end}
              onChange={(e) =>
                set({ ...filters, start: e.target.value || undefined })
              }
            />
          </label>
          <label>
            {tr("ui.to")}
            <input
              type="date"
              value={filters.end ?? ""}
              min={filters.start}
              onChange={(e) =>
                set({ ...filters, end: e.target.value || undefined })
              }
            />
          </label>
          <label>
            {tr("ui.groupBy")}
            <select
              value={filters.period}
              onChange={(e) => set({ ...filters, period: e.target.value })}
            >
              {Object.entries({
                week: tr("ui.week"),
                month: tr("ui.month"),
                quarter: tr("ui.quarter"),
                year: tr("ui.year"),
                release: tr("ui.release"),
              }).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        </div>
        <details>
          <summary>
            {tr("ui.additionalFilters")}{" "}
            {Object.values(filters.filters).filter(Boolean).length}
          </summary>
          <div className="batch-grid">
            {Object.entries(choices).map(([k, values]) => (
              <label key={k}>
                {label(k)}
                <select
                  value={filters.filters[k] ?? ""}
                  onChange={(e) =>
                    set({
                      ...filters,
                      filters: { ...filters.filters, [k]: e.target.value },
                    })
                  }
                >
                  <option value="">{tr("ui.all")}</option>
                  {values.map((v) => (
                    <option key={v} value={v}>
                      {v === "9-11" ? tr("ui.scoreRange") : show(v, k)}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        </details>
        <div className="row">
          <button
            onClick={() =>
              set({ ...initial, dataset: filters.dataset, batch: undefined })
            }
          >
            {tr("ui.clearFilters")}
          </button>
          <button disabled={result.isFetching} onClick={() => result.refetch()}>
            {tr("ui.refreshReport")}
          </button>
          {["xlsx", "csv"].map((kind) => (
            <button
              key={kind}
              disabled={!data || save.isPending}
              onClick={() => save.mutate({ filters, kind })}
            >
              {tr("ui.export")} {kind.toUpperCase()}
            </button>
          ))}
        </div>
      </section>
      {result.isFetching && <p role="status">{tr("ui.aggregatingRecords")}</p>}
      {(result.error || save.error) && (
        <p role="alert">{(result.error || save.error)?.message}</p>
      )}
      {data && (
        <>
          <p>
            {production
              ? tr("ui.theRateUsesTheProductionFieldAmong")
              : tr("ui.fullCoverageAmongConclusiveClassificationsTheMatrix")}
          </p>
          {!tables.tickets.length && (
            <p>
              {production
                ? tr("ui.noAuditsFoundSelectProductionAuditIn")
                : tr("ui.noEvaluationsWithVerifiedScopeInThis")}
            </p>
          )}
          {!!summary && (
            <div className="metrics">
              {Object.entries(summary)
                .filter(([k]) => !["period", "mode"].includes(k))
                .map(([k, v]) => (
                  <article key={k} className="panel">
                    <small>{label(k)}</small>
                    <h2>
                      {show(v)}
                      {v != null &&
                      [
                        "requirements",
                        "tests",
                        "filled",
                        "rate",
                        "divergence_rate",
                        "potential_rate",
                      ].includes(k)
                        ? "%"
                        : ""}
                    </h2>
                  </article>
                ))}
            </div>
          )}
          <section className="stack evidence scenario-form">
            <div className="row">
              {Object.keys(tables)
                .filter((k) => k !== "summary")
                .map((k) => (
                  <button
                    key={k}
                    aria-pressed={active === k}
                    onClick={() => select(k)}
                  >
                    {label(k)}
                  </button>
                ))}
            </div>
            <h2>{label(active)}</h2>
            {["evolution", "escapes"].includes(active) && (
              <Trend
                key={active + JSON.stringify(filters)}
                production={production}
                rows={tables[active] ?? []}
              />
            )}
            {active === "escape_matrix" && (
              <p>{tr("ui.onlyDeclarationsWithScenariosInTheSame")}</p>
            )}
            {active === "matrix" && (
              <p>{tr("ui.rowsShowRequirementsAndColumnsShowTests")}</p>
            )}
            {active === "tickets" && !production && (
              <p>
                {tr("ui.localValidityComparesAvailableIndexesSettingsGlossary")}
              </p>
            )}
            {active === "inconsistencies" && (
              <p>{tr("ui.selectReviewToCheckTheEvidenceAnd")}</p>
            )}
            <ReportTable
              key={active + JSON.stringify(filters)}
              rows={tables[active] ?? []}
              name={active}
              url={data.url}
            />
          </section>
        </>
      )}
    </div>
  );
}
