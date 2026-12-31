import { t as tr, locale, display } from "../i18n";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import {
  overview,
  jobs,
  enqueue,
  cancel,
  type Job,
  type Source,
  type Mode,
} from "../services/knowledge";
import { Settings, ModeSelector, names } from "../features/knowledge/Settings";

const health = {
  ready: ["Atualizada", "green"],
  missing: ["Sem índice", "neutral"],
  unknown: ["Sem data", "neutral"],
  stale: ["Desatualizada", "amber"],
  error: ["Verificar índice", "red"],
};
const states = {
  get queued() {
    return tr("ui.queued");
  },
  get running() {
    return tr("ui.running");
  },
  get succeeded() {
    return tr("ui.completedAlt");
  },
  get partial() {
    return tr("ui.partial");
  },
  get failed() {
    return tr("ui.failed");
  },
  get cancelled() {
    return tr("ui.canceledAlt");
  },
};
function date(iso: string | null) {
  return iso ? new Date(iso).toLocaleString(locale()) : tr("ui.noRecord");
}
const active = (j: Job) => j.status === "queued" || j.status === "running";

export default function Knowledge() {
  const client = useQueryClient();
  const [mode, setMode] = useState<Mode>("incremental");
  const info = useQuery({
    queryKey: ["knowledge", locale()],
    queryFn: ({ signal }) => overview(signal),
  });
  const history = useQuery({
    queryKey: ["knowledge-jobs", locale()],
    queryFn: ({ signal }) => jobs(signal),
    refetchInterval: (q) => (q.state.data?.some(active) ? 2000 : 15000),
  });
  const last = history.data
    ?.filter((j) => !active(j))
    .map((j) => j.finished_at)
    .sort()
    .at(-1);
  useEffect(() => {
    if (last) {
      client.invalidateQueries({ queryKey: ["knowledge"] });
      client.invalidateQueries({ queryKey: ["glossary"] });
    }
  }, [last, client]);
  const action = useMutation({
    mutationFn: async (value: number | Job["source"]) => {
      if (typeof value === "number") await cancel(value);
      else await enqueue(value, mode);
    },
    onSettled: () => client.invalidateQueries({ queryKey: ["knowledge-jobs"] }),
  });
  const running = history.data?.filter(active) ?? [];
  function blocked(source: Job["source"]) {
    return (
      action.isPending ||
      running.some(
        (j) => source === "all" || j.source === "all" || j.source === source,
      )
    );
  }
  function start(source: Job["source"]) {
    if (
      mode === "full" &&
      source !== "glossary" &&
      !confirm(tr("ui.rebuildSelectedIndexesAndReconcileDataWith"))
    )
      return;
    action.mutate(source);
  }
  if (info.isPending) return <p role="status">{tr("ui.checkingIndexes")}</p>;
  if (info.isError)
    return (
      <button onClick={() => info.refetch()}>
        {tr("ui.failedToQueryIndexesTryAgain")}
      </button>
    );
  const data = info.data;
  return (
    <div className="stack kb">
      <div className="row between">
        <div>
          <h1>{tr("ui.knowledgeBase")}</h1>
          <p>
            {data.project} ·{" "}
            {data.next_run
              ? tr("ui.nextSyncIn") + " " + date(data.next_run)
              : tr("ui.scheduleDisabled")}
          </p>
        </div>
        <button
          onClick={() => {
            info.refetch();
            history.refetch();
          }}
          disabled={info.isFetching}
        >
          <RefreshCw />
          {tr("ui.refreshPanel")}
        </button>
      </div>
      <div className="row">
        <ModeSelector label={tr("ui.syncMode")} mode={mode} change={setMode} />
        <button
          className="primary"
          disabled={blocked("all")}
          onClick={() => start("all")}
        >
          {tr("ui.syncAll")}
        </button>
        <small>{tr("ui.includesEnabledSourcesUseAFullSync")}</small>
      </div>
      {action.isError && <p role="alert">{action.error.message}</p>}
      {history.isError && (
        <button onClick={() => history.refetch()}>
          {tr("ui.reloadHistory")}
        </button>
      )}
      {running.map((j) => (
        <section className="stack evidence" key={j.id} aria-live="polite">
          <div className="row between">
            <strong>
              #{j.id} · {names[j.source]} · {states[j.status]}
            </strong>
            {j.status === "queued" && (
              <button
                onClick={() => action.mutate(j.id)}
                disabled={action.isPending}
              >
                {tr("ui.cancelTask")}
              </button>
            )}
          </div>
          <p>
            {j.stage} · {j.progress}%
          </p>
          <progress value={j.progress} max="100" aria-label={j.stage} />
        </section>
      ))}
      <div className="kb-grid">
        {data.sources.map((s) => {
          const [label, color] = health[s.status];
          const enabled = data.policy.sources.includes(s.source);
          return (
            <article className="stack evidence" key={s.source}>
              <div className="row between">
                <h3>{names[s.source]}</h3>
                <span className={"badge " + color}>{display(label)}</span>
              </div>
              <div className="row">
                <strong className="kb-number">
                  {s.count?.toLocaleString(locale()) ?? "—"}
                </strong>
                <small>{s.detail}</small>
              </div>
              <small>
                {tr("ui.lastUpdateOrCheck")} {date(s.synced_at)}
              </small>
              {!!Object.keys(s.products).length && (
                <details>
                  <summary>
                    {tr("ui.byProduct")}
                    {Object.keys(s.products).length})
                  </summary>
                  {Object.entries(s.products).map(([name, count]) => (
                    <p key={name}>
                      {name} · {count}
                    </p>
                  ))}
                  {s.source === "tests" && (
                    <small>{tr("ui.oneCaseCanBelongToSeveralProducts")}</small>
                  )}
                </details>
              )}
              <div className="row">
                {s.source === "glossary" ? (
                  <>
                    <Link to="/glossary">{tr("ui.reviewTerms")}</Link>
                    <button
                      disabled={blocked(s.source)}
                      onClick={() => start(s.source)}
                    >
                      {tr("ui.extractTerms")}
                    </button>
                  </>
                ) : (
                  <button
                    aria-label={tr("ui.sync") + " " + names[s.source]}
                    disabled={!enabled || blocked(s.source)}
                    onClick={() => start(s.source)}
                  >
                    {enabled ? tr("ui.sync") : tr("ui.disabled")}
                  </button>
                )}
              </div>
            </article>
          );
        })}
      </div>
      <Settings policy={data.policy} />
      <h2>{tr("ui.recentRuns")}</h2>
      {history.isPending && <p>{tr("ui.loadingHistory")}</p>}
      {history.data && !history.data.some((j) => !active(j)) && (
        <p>{tr("ui.noCompletedRuns")}</p>
      )}
      {history.data
        ?.filter((j) => !active(j))
        .map((j) => (
          <details className="evidence" key={j.id}>
            <summary>
              #{j.id} · {names[j.source]} · {states[j.status]} ·{" "}
              {date(j.finished_at)}
            </summary>
            <p>
              {j.trigger === "schedule" ? tr("ui.scheduled") : "Manual"} ·{" "}
              {j.mode === "full" ? tr("ui.fullAlt") : "Incremental"}{" "}
              {tr("ui.start")} {date(j.started_at)}
            </p>
            {Object.entries(j.results).map(([key, r]) => (
              <p key={key}>
                <strong>{names[key as Source]}</strong> ·{" "}
                {r.error ??
                  [
                    r.count != null && r.count + " " + tr("ui.recordCount"),
                    r.changed != null &&
                      r.changed + " " + tr("ui.changedCount"),
                    r.embeddings != null && r.embeddings + " embeddings",
                    r.proposals != null &&
                      r.proposals + " " + tr("ui.proposals"),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
              </p>
            ))}
            {j.error && !Object.keys(j.results).length && <p>{j.error}</p>}
          </details>
        ))}
    </div>
  );
}
