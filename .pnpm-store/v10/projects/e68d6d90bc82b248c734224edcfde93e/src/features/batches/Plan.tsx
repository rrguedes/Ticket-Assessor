import { t as tr, display, locale } from "../../i18n";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  plan,
  type Selection,
  type Decision,
  checks,
} from "../../services/batches";
import type { Check, Evaluation } from "../../types";

const names = (): Record<string, string> => ({
  get quality() {
    return tr("ui.quality");
  },
  get production() {
    return tr("ui.production");
  },
  ...Object.fromEntries(
    Object.entries(checks).map(([key, value]) => [key.slice(6), value]),
  ),
});
const status = {
  get pending() {
    return tr("ui.pending");
  },
  get current() {
    return tr("ui.upToDate");
  },
  get stale() {
    return tr("ui.outdated");
  },
};
export const modes = {
  incremental: "Incremental",
  get full() {
    return tr("ui.fullAlt");
  },
  get pending() {
    return tr("ui.pendingOnly");
  },
  get stale() {
    return tr("ui.outdatedOnly");
  },
};

function Reasons({ reasons }: { reasons: Record<string, string> }) {
  return (
    <>
      {Object.entries(reasons).map(([key, value]) => (
        <p key={key}>
          {names()[key]} · {display(value)}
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
          {" "}
          ·{" "}
          <Link to={"/history/" + item.ticket_id + "/" + item.evaluation_id}>
            {tr("ui.viewEvaluation")}
          </Link>
        </>
      )}
      <Reasons reasons={item.reasons} />
      {!!item.reuse.length && (
        <p>
          {tr("ui.reusable")} {item.reuse.map((k) => names()[k]).join(", ")}
        </p>
      )}
    </div>
  );
}
function usePlan(selection: Selection, enabled: boolean) {
  return useQuery({
    queryKey: ["analysis-plan", selection, locale()],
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
  if (!selection.ids.length) return <p>{tr("ui.selectAtLeastOneTicket")}</p>;
  const rows = query.data ?? [];
  const count = rows.filter((r) => r.execute).length;
  return (
    <>
      {query.isFetching ? (
        <p role="status">{tr("ui.checkingVersions")}</p>
      ) : query.error ? (
        <p role="alert">
          {query.error.message}{" "}
          <button onClick={() => query.refetch()}>{tr("ui.tryAgain")}</button>
        </p>
      ) : (
        <div className="stack">
          <strong>
            {count} {tr("ui.toEvaluate")} {rows.length - count}{" "}
            {tr("ui.withoutNewAnalysis")}
          </strong>
          <span>
            {Object.entries(status)
              .map(
                ([key, label]) =>
                  label + " · " + rows.filter((r) => r.status === key).length,
              )
              .join(" / ")}
          </span>
          <details>
            <summary>{tr("ui.reasonsByTicket")}</summary>
            <div className="batch-list stack">
              {rows.map((r) => (
                <DecisionRow key={r.ticket_id} item={r} />
              ))}
            </div>
          </details>
          <small>{tr("ui.estimateBasedOnAzureRevisionTheRun")}</small>
        </div>
      )}
      <div>
        <button
          className="primary"
          disabled={
            busy ||
            (selection.mode !== "full" &&
              (query.isFetching || !!query.error || !count))
          }
          onClick={start}
        >
          {busy ? tr("ui.queuing") : tr("ui.startBatch")}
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
      mode: "incremental",
      checks: {
        check_scenarios: false,
        check_requirements: selected.includes("requirements"),
        check_documents: selected.includes("documents"),
        check_test_cases:
          selected.includes("test_cases") ||
          selected.includes("additional_coverage"),
        check_existing_defects: selected.includes("existing_defects"),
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
          {query.isFetching ? tr("ui.querying") : tr("ui.checkValidity")}
        </button>
        <button type="button" onClick={update}>
          {tr("ui.updateIncrementally")}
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
  if (!info?.mode) {
    if (Object.keys(item.artifacts ?? {}).length || item.analysis_language)
      return null;
    return <small>{tr("ui.legacyEvaluationWithoutVersionTracking")}</small>;
  }
  const { reused = [], retryable = [], reasons = {} } = info;
  return (
    <details>
      <summary>
        {modes[info.mode]} {tr("ui.revision")}{" "}
        {info.revision ?? tr("ui.unavailableAlt")} · {reused.length}{" "}
        {tr("ui.analysesReused")}
      </summary>
      {info.previous_id && (
        <Link to={"/history/" + item.ticket_id + "/" + info.previous_id}>
          {tr("ui.previousEvaluation")}
        </Link>
      )}
      <Reasons reasons={reasons} />
      {!!reused.length && (
        <p>
          {tr("ui.reusedAlt")} {reused.map((k) => names()[k]).join(", ")}
        </p>
      )}
      {!!retryable.length && (
        <p>
          {tr("ui.reprocessingRequired")}{" "}
          {retryable.map((k) => names()[k]).join(", ")}
        </p>
      )}
    </details>
  );
}
