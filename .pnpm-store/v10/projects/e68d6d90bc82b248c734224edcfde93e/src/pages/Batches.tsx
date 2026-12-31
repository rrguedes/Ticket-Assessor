import { t as tr, locale, analysisLanguage } from "../i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { modes } from "../features/batches/Plan";
import { Link } from "react-router-dom";
import { SelectionForm } from "../features/batches/SelectionForm";
import { list, control } from "../services/batches";

const labels: Record<string, string> = {
  get queued() {
    return tr("ui.queued");
  },
  get running() {
    return tr("ui.running");
  },
  get paused() {
    return tr("ui.paused");
  },
  get pausing() {
    return tr("ui.pauseRequested");
  },
  get cancelling() {
    return tr("ui.cancellationRequested");
  },
  get cancelled() {
    return tr("ui.canceled");
  },
  get partial() {
    return tr("ui.completedWithErrors");
  },
  get failed() {
    return tr("ui.failed");
  },
  get succeeded() {
    return tr("ui.completed");
  },
};
export default function Batches() {
  const client = useQueryClient();
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["batches"] });
  };
  const jobs = useQuery({
    queryKey: ["batches", locale()],
    queryFn: ({ signal }) => list(signal),
    refetchInterval: (q) =>
      q.state.data?.some((j) =>
        ["running", "queued", "pausing", "cancelling"].includes(j.status),
      )
        ? 3000
        : 30000,
  });
  const change = useMutation({
    mutationFn: ({ id, action }: { id: number; action: string }) =>
      control(id, action),
    onSettled: refresh,
  });
  return (
    <div className="stack kb">
      <h1>{tr("ui.batchAnalysis")}</h1>
      <p>{tr("ui.theServerProcessesOneTicketAtA")}</p>
      <SelectionForm refresh={refresh} />
      <div className="row between">
        <h2>{tr("ui.runs")}</h2>
        <button onClick={refresh}>{tr("ui.refreshBatches")}</button>
      </div>
      {jobs.isPending && <p>{tr("ui.loadingBatches")}</p>}
      {jobs.error && <p role="alert">{jobs.error.message}</p>}
      {change.error && <p role="alert">{change.error.message}</p>}
      {jobs.data?.length === 0 && <p>{tr("ui.noBatchesStarted")}</p>}
      {jobs.data?.map((j) => {
        const done = Object.values(j.results);
        const failed = done.filter((r) => r.error).length;
        const button = (action: string, title: string) => (
          <button
            disabled={change.isPending}
            onClick={() => {
              if (
                action !== "cancel" ||
                window.confirm(tr("ui.cancelTheRestOfThisBatch"))
              )
                change.mutate({ id: j.id, action });
            }}
          >
            {title}
          </button>
        );
        return (
          <article className="stack evidence" key={j.id}>
            <div className="row between">
              <strong>
                {tr("ui.batch")}
                {j.id} · {modes[j.payload.mode]} ·{" "}
                {new Date(j.created_at).toLocaleString(locale())}
              </strong>
              <span role="status">{labels[j.status]}</span>
            </div>
            <small>{analysisLanguage(j.analysis_language, "batch")}</small>
            <progress
              aria-label={tr("ui.batchProgress") + " " + j.id}
              max={100}
              value={j.progress}
            />
            <span>
              {done.length} {tr("ui.of")} {j.payload.ids.length}{" "}
              {tr("ui.processed")} · {failed} {tr("ui.failedCount")}{" "}
              {j.stage && "· " + tr("ui.evaluating") + " #" + j.stage}
            </span>
            <div className="row">
              {["queued", "running"].includes(j.status) &&
                button("pause", tr("ui.pause"))}
              {j.status === "paused" && button("resume", tr("ui.resume"))}
              {["queued", "running", "paused", "pausing"].includes(j.status) &&
                button("cancel", tr("ui.cancelBatch"))}
              {["failed", "partial"].includes(j.status) &&
                button("retry", tr("ui.retryFailures"))}
            </div>
            <Link
              to={
                "/reports?batch=" +
                j.id +
                "&dataset=" +
                (j.payload.purpose ?? "evaluation")
              }
            >
              {tr("ui.viewReportForBatch")}
              {j.id}
            </Link>
            <details>
              <summary>{tr("ui.ticketsAndResults")}</summary>
              <div className="batch-list">
                {j.payload.ids.map((id) => {
                  const r = j.results[id];
                  return (
                    <p key={id}>
                      {r?.audit_id ? (
                        "#" +
                        id +
                        (r.reused
                          ? " " + tr("ui.auditReused")
                          : " · " + tr("ui.auditedDone"))
                      ) : r?.skipped ? (
                        "#" + id + " " + tr("ui.outsideSelectedMode")
                      ) : r?.evaluation_id ? (
                        <Link to={"/history/" + id + "/" + r.evaluation_id}>
                          #{id} ·{" "}
                          {r.reused
                            ? tr("ui.reused")
                            : r.error
                              ? tr("ui.incomplete")
                              : tr("ui.openEvaluation")}
                        </Link>
                      ) : (
                        "#" +
                        id +
                        " · " +
                        (r?.error ??
                          (j.stage === String(id)
                            ? tr("ui.inProgress")
                            : j.status === "cancelled"
                              ? tr("ui.canceled")
                              : tr("ui.pending")))
                      )}
                    </p>
                  );
                })}
              </div>
            </details>
          </article>
        );
      })}
    </div>
  );
}
