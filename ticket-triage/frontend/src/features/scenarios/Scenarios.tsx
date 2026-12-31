import { t as tr, locale, display } from "../../i18n";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { External } from "../../components/Common";
import { artifactLabel } from "../../utils";
import {
  analyzeScenarios,
  benchmark,
  saveReview,
  scenarios,
  type Review,
  type ScenarioData,
  type ScenarioResult,
  type Status,
} from "../../services/scenarios";

const levels: Record<Status, string> = {
  get covered() {
    return tr("ui.full");
  },
  get partially_covered() {
    return tr("ui.partial");
  },
  get not_covered() {
    return tr("ui.notIdentified");
  },
  get inconclusive() {
    return tr("ui.inconclusive");
  },
};
function ids(text: string) {
  return text.trim()
    ? text
        .trim()
        .split(/[,\s]+/)
        .map(Number)
    : [];
}
function Feedback({
  id,
  index,
  review,
}: {
  id: number;
  index: number;
  review?: Review;
}) {
  const client = useQueryClient();
  const [error, setError] = useState("");
  const save = useMutation({
    mutationFn: (data: Review) => saveReview(id, index, data),
    onSuccess: (value) => {
      client.setQueryData<ScenarioData>(
        ["scenarios", id],
        (old) => old && { ...old, reviews: { ...old.reviews, [index]: value } },
      );
      client.invalidateQueries({ queryKey: ["scenario-benchmark"] });
    },
  });
  return (
    <details>
      <summary>
        {review ? tr("ui.reviewSavedEdit") : tr("ui.reviewClassification")}
      </summary>
      <form
        className="stack scenario-form"
        onChange={() => {
          if (!save.isPending) save.reset();
          setError("");
        }}
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const data: Review = {
            requirements: form.get("requirements") as Status,
            tests: form.get("tests") as Status,
            requirement_ids: ids(String(form.get("requirement_ids"))),
            case_ids: ids(String(form.get("case_ids"))),
            comment: String(form.get("comment")),
          };
          for (const [status, values] of [
            [data.requirements, data.requirement_ids],
            [data.tests, data.case_ids],
          ] as const) {
            if (
              values.length > 50 ||
              values.some((n) => !Number.isSafeInteger(n) || n <= 0) ||
              new Set(values).size !== values.length ||
              (status === "not_covered" && values.length)
            ) {
              setError(tr("ui.useUpTo50DistinctPositiveIDs"));
              return;
            }
          }
          save.mutate(data);
        }}
      >
        <p>{tr("ui.enterExpectedCoverageAndCorrectIDsIncluding")}</p>
        {(["requirements", "tests"] as const).map((kind) => {
          const key = kind === "requirements" ? "requirement_ids" : "case_ids";
          const name =
            kind === "requirements"
              ? tr("ui.requirementsAltAlt")
              : tr("ui.testsAltAltAlt");
          return (
            <div className="scenario-fields" key={kind}>
              <label>
                {tr("ui.expectedCoverageFor")} {name}
                <select
                  name={kind}
                  required
                  defaultValue={review?.[kind] ?? ""}
                >
                  <option value="">{tr("ui.select")}</option>
                  {Object.entries(levels).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {tr("ui.idsFor")} {name}
                <input name={key} defaultValue={review?.[key].join(", ")} />
              </label>
            </div>
          );
        })}
        <label>
          {tr("ui.rationale")}
          <textarea
            name="comment"
            maxLength={1500}
            defaultValue={review?.comment}
          />
        </label>
        <button disabled={save.isPending}>
          {save.isPending ? tr("ui.saving") : tr("ui.saveReview")}
        </button>
        {save.isSuccess && <p role="status">{tr("ui.reviewRecorded")}</p>}
        {(error || save.isError) && (
          <p role="alert">{error || tr("ui.couldNotSaveReview")}</p>
        )}
      </form>
    </details>
  );
}

function Evidence({ result: r }: { result: ScenarioResult }) {
  return (
    <>
      <div className="row">
        <span className="badge neutral">
          {tr("ui.requirementsAlt")} {levels[r.requirements.status]}
        </span>
        <span className="badge neutral">
          {tr("ui.testsAltAlt")} {levels[r.test_status]}
        </span>
      </div>
      <p className="notice">{r.diagnosis}</p>
      <p>{r.requirements.summary}</p>
      {r.requirements.gaps.map((gap, i) => (
        <p key={i}>
          <strong>{gap.description}</strong> {gap.recommendation}
        </p>
      ))}
      <p>{r.tests.conclusion}</p>
      {r.pairs.map((p) => (
        <p key={p.requirement_id + "-" + p.case_id}>
          #{p.requirement_id} ↔ #{p.case_id} ·{" "}
          {p.formal
            ? tr("ui.testLinkConfirmedInDevOps")
            : p.formal === null
              ? tr("ui.devopsUnavailable")
              : tr("ui.noTestLinkInDevOps")}{" "}
          ·{" "}
          {p.inferred
            ? tr("ui.sharedScenarioSuggestedByAI")
            : tr("ui.reviewMatchInThisScenario")}
        </p>
      ))}
      {!r.pairs.length && (
        <small>{tr("ui.noPairIdentifiedAmongCandidates")}</small>
      )}
      <details>
        <summary>{tr("ui.requirementsAndTestEvidence")}</summary>
        {r.requirements.candidates.map((c) => {
          const match = r.requirements.requirements.find(
            (m) => m.requirement_id === c.requirement_id,
          );
          return (
            <section key={c.requirement_id}>
              <External href={c.url}>
                #{c.requirement_id} · {c.title}
              </External>
              <p>{match?.justification ?? tr("ui.retrievedCandidate")}</p>
              {match ? (
                <blockquote>{match.evidence}</blockquote>
              ) : (
                <details>
                  <summary>{tr("ui.retrievedExcerpt")}</summary>
                  <p>{c.content}</p>
                </details>
              )}
            </section>
          );
        })}
        {r.cases.map((c) => {
          const match = r.tests.analysis.find(
            (m) => m.test_case_id === c.case_id,
          );
          return (
            <section key={c.case_id}>
              <External href={c.url}>
                #{c.case_id} · {c.title}
              </External>
              <p>
                {display(match?.coverage ?? "")} ·{" "}
                {match?.justification ?? tr("ui.noIndividualAnalysis")}
              </p>
              <details>
                <summary>{tr("ui.testContent")}</summary>
                <p>{c.content}</p>
              </details>
              <p>{match?.coverage_gaps.join(" · ")}</p>
            </section>
          );
        })}
      </details>
    </>
  );
}

function percent(n: number | null) {
  return n === null
    ? tr("ui.noReference")
    : (100 * n).toLocaleString(locale(), { maximumFractionDigits: 1 }) + "%";
}
function Benchmark() {
  const stats = useQuery({
    queryKey: ["scenario-benchmark"],
    queryFn: ({ signal }) => benchmark(signal),
  });
  return (
    <details>
      <summary>{tr("ui.projectBenchmark")}</summary>
      {stats.isPending ? (
        <p>{tr("ui.calculating")}</p>
      ) : stats.isError ? (
        <button onClick={() => stats.refetch()}>
          {tr("ui.reloadMetrics")}
        </button>
      ) : !stats.data.length ? (
        <p>{tr("ui.noReviewedScenariosYet")}</p>
      ) : (
        <>
          <p>{tr("ui.historicalResultsByVersionSamplesMayVary")}</p>
          {stats.data.map((group, i) => (
            <section key={i}>
              <strong>
                {group.model} · {group.embedding_model} · {group.prompt_version}
              </strong>
              <p>
                {group.samples} {tr("ui.reviews")}{" "}
                {group.mean_seconds.toLocaleString(locale(), {
                  minimumFractionDigits: 1,
                  maximumFractionDigits: 1,
                })}{" "}
                {tr("ui.sPerScenario")}
              </p>
              {(["requirements", "tests"] as const).map((kind) => {
                const m = group[kind];
                return (
                  <p key={kind}>
                    {kind === "tests" ? tr("ui.tests") : tr("ui.requirements")}{" "}
                    · {tr("ui.accuracy")} {percent(m.accuracy)} ({m.labeled}{" "}
                    {tr("ui.classifiedRecall")} {percent(m.recall)} (
                    {m.expected} {tr("ui.idsFalseNegatives")} {m.false_gaps}{" "}
                    {tr("ui.incorrectFullCoverage")} {m.false_coverage}
                  </p>
                );
              })}
            </section>
          ))}
        </>
      )}
    </details>
  );
}

export function Scenarios({ id, ticket }: { id: number; ticket: string }) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["scenarios", id],
    queryFn: ({ signal }) => scenarios(id, signal),
    retry: false,
  });
  const run = useMutation({
    mutationFn: () => analyzeScenarios(id),
    onSuccess: (report) => {
      client.setQueryData<ScenarioData>(["scenarios", id], (old) => ({
        report,
        reviews: old?.reviews ?? {},
      }));
    },
  });
  if (query.isPending) return <p role="status">{tr("ui.checkingScenarios")}</p>;
  if (query.isError)
    return (
      <button onClick={() => query.refetch()}>
        {tr("ui.reloadScenarios")}
      </button>
    );
  const { report, reviews } = query.data;
  return (
    <div className="stack scenario">
      <h3>
        {tr("ui.traceabilityForTicket")}
        {ticket}
      </h3>
      <p>{tr("ui.checkEachBehaviorAgainstRequirementsAndTests")}</p>
      {!report ? (
        <>
          <button disabled={run.isPending} onClick={() => run.mutate()}>
            {run.isPending
              ? tr("ui.analyzingScenarios")
              : tr("ui.analyzeScenarios")}
          </button>
          {run.isError && (
            <p role="alert">{tr("ui.analysisFailedCheckTheIndexesAndTry")}</p>
          )}
        </>
      ) : (
        <>
          <small>
            {report.project} · {report.model} · {report.prompt_version}
          </small>
          <small>{artifactLabel(report.artifact)}</small>
          {report.links === null ? (
            <p className="notice">
              {tr("ui.linksUnavailableFormalLinksRemainUnknown")}
            </p>
          ) : (
            <details>
              <summary>
                {tr("ui.devopsRelationshipsBetweenRetrievedItems")}
                {report.links.length})
              </summary>
              {report.links.map((l, i) => (
                <p key={i}>
                  #{l.source_id}{" "}
                  {l.relation === "System.LinkTypes.Related"
                    ? tr("ui.relatedTo")
                    : tr("ui.testedBy")}{" "}
                  #{l.target_id}
                </p>
              ))}
            </details>
          )}
          {report.results.map((result, index) => (
            <article className="evidence stack" key={index}>
              <h3>
                {index + 1}. {result.scenario.behavior}
              </h3>
              <blockquote>{result.scenario.source}</blockquote>
              <Evidence result={result} />
              <Feedback id={id} index={index} review={reviews[index]} />
            </article>
          ))}
        </>
      )}
      <Benchmark />
    </div>
  );
}
