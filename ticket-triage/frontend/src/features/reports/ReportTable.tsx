import { t as tr, locale, display } from "../../i18n";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient, useMutation } from "@tanstack/react-query";
import { review, type DataRow } from "../../services/reports";

const labels: Record<string, string> = {
  get resolution_days() {
    return tr("ui.daysToResolution");
  },
  get divergence_rate() {
    return tr("ui.mismatchAlt");
  },
  get potential_rate() {
    return tr("ui.potentialRate");
  },
  get escape_scenarios() {
    return tr("ui.escapeScenarios");
  },
  get escape_matrix() {
    return tr("ui.escapeMatrix");
  },
  get scenario_coverage() {
    return tr("ui.coverageByScenario");
  },
  get requirement_ids() {
    return tr("ui.citedRequirements");
  },
  get case_ids() {
    return tr("ui.analyzedTests");
  },
  get requirement_summary() {
    return tr("ui.requirementsAssessment");
  },
  get test_summary() {
    return tr("ui.testAssessment");
  },
  get problem() {
    return tr("ui.problem");
  },
  get actual() {
    return tr("ui.observedBehavior");
  },
  get expected() {
    return tr("ui.expectedResult");
  },
  get condition() {
    return tr("ui.condition");
  },
  get observable() {
    return tr("ui.observation");
  },
  get operation() {
    return tr("ui.operation");
  },
  get validity() {
    return tr("ui.localValidity");
  },
  get audited() {
    return tr("ui.assessedCriteria");
  },
  get adjusted() {
    return tr("ui.afterReview");
  },
  tickets: "Tickets",
  get summary() {
    return tr("ui.summary");
  },
  get escapes() {
    return tr("ui.escapesByMode");
  },
  get inconsistencies() {
    return tr("ui.fieldReview");
  },
  get evolution() {
    return tr("ui.trend");
  },
  get products() {
    return tr("ui.products");
  },
  get matrix() {
    return tr("ui.coverageMatrix");
  },
  get quality() {
    return tr("ui.qualityIssues");
  },
  get trace() {
    return tr("ui.traceability");
  },
  get coverage() {
    return tr("ui.coverage");
  },
  get efficiency() {
    return tr("ui.processing");
  },
  get recurrence() {
    return tr("ui.possibleRecurrences");
  },
  get processing() {
    return tr("ui.batchErrors");
  },
  get count() {
    return tr("ui.records");
  },
  get rate() {
    return tr("ui.rate");
  },
  get mode() {
    return tr("ui.mode");
  },
  get period() {
    return tr("ui.period");
  },
  get declared() {
    return tr("ui.declared");
  },
  get potential() {
    return tr("ui.additionalPotentialEscapes");
  },
  get confirmed() {
    return tr("ui.confirmedInReview");
  },
  get divergence() {
    return tr("ui.mismatches");
  },
  get filled() {
    return tr("ui.completion");
  },
  get requirements() {
    return tr("ui.requirements");
  },
  get tests() {
    return tr("ui.tests");
  },
  get score() {
    return tr("ui.averageScore");
  },
  get scenarios() {
    return tr("ui.scenarios");
  },
  gaps: "Gaps",
  ticket: "Ticket",
  get audit() {
    return tr("ui.audit");
  },
  get date() {
    return tr("ui.date");
  },
  get title() {
    return tr("ui.title");
  },
  get type() {
    return tr("ui.type");
  },
  get state() {
    return tr("ui.state");
  },
  get revision() {
    return tr("ui.revisionAlt");
  },
  get field() {
    return tr("ui.productionField");
  },
  get modes() {
    return tr("ui.modes");
  },
  get signal() {
    return tr("ui.evidence");
  },
  get quote() {
    return tr("ui.excerpt");
  },
  get reason() {
    return tr("ui.rationale");
  },
  get confidence() {
    return tr("ui.confidence");
  },
  get classification() {
    return tr("ui.classification");
  },
  get review() {
    return tr("ui.humanReview");
  },
  get comment() {
    return tr("ui.comment");
  },
  get origin() {
    return tr("ui.modeSource");
  },
  get product() {
    return tr("ui.product");
  },
  get area() {
    return tr("ui.area");
  },
  get iteration() {
    return tr("ui.iteration");
  },
  get severity() {
    return tr("ui.severity");
  },
  get release() {
    return tr("ui.release");
  },
  get execution() {
    return tr("ui.run");
  },
  get position() {
    return tr("ui.scenario");
  },
  get behavior() {
    return tr("ui.behavior");
  },
  get reviewed() {
    return tr("ui.reviewed");
  },
  get priority() {
    return tr("ui.priority");
  },
  get action() {
    return tr("ui.suggestedAction");
  },
  get evaluation() {
    return tr("ui.evaluation");
  },
  get failure() {
    return tr("ui.technicalFailure");
  },
  get error() {
    return tr("ui.error");
  },
  get model() {
    return tr("ui.modelAlt");
  },
  get seconds() {
    return tr("ui.seconds");
  },
  get assigned_to() {
    return tr("ui.assignedTo");
  },
  get deficiencies() {
    return tr("ui.issues");
  },
  get similar() {
    return tr("ui.similar");
  },
  get indicator() {
    return tr("ui.criterion");
  },
  get total() {
    return tr("ui.full");
  },
  get partial() {
    return tr("ui.partial");
  },
  get missing() {
    return tr("ui.absent");
  },
  get uncertain() {
    return tr("ui.inconclusiveAlt");
  },
  get unavailable() {
    return tr("ui.noResult");
  },
  get denominator() {
    return tr("ui.denominator");
  },
  get reused() {
    return tr("ui.reusedAltAlt");
  },
  get failures() {
    return tr("ui.failures");
  },
  get missing_scenarios() {
    return tr("ui.noScenarios");
  },
  get formal_rate() {
    return tr("ui.formalLinks");
  },
  formal: "Formal",
  get inferred() {
    return tr("ui.inferred");
  },
  get requirement_id() {
    return tr("ui.requirement");
  },
  get case_id() {
    return tr("ui.test");
  },
  get issue() {
    return tr("ui.occurrence");
  },
  get band() {
    return tr("ui.score");
  },
  get incorrect() {
    return tr("ui.possibleIncorrectMarking");
  },
  get conflict() {
    return tr("ui.conflictingInformation");
  },
  get unknown() {
    return tr("ui.noInformation");
  },
  get negative() {
    return tr("ui.negative");
  },
  get positive() {
    return tr("ui.positive");
  },
  get absent() {
    return tr("ui.noIndication");
  },
  get high() {
    return tr("ui.high");
  },
  get medium() {
    return tr("ui.medium");
  },
  get low() {
    return tr("ui.low");
  },
  get description() {
    return tr("ui.description");
  },
  tags: "Tags",
  get production() {
    return tr("ui.production");
  },
  get acceptance() {
    return tr("ui.acceptance");
  },
  get impact() {
    return tr("ui.impact");
  },
  get environment() {
    return tr("ui.environment");
  },
  get evidence() {
    return tr("ui.evidenceAlt");
  },
  get component() {
    return tr("ui.component");
  },
  get numerator() {
    return tr("ui.numerator");
  },
  get duration() {
    return tr("ui.duration");
  },
  get created() {
    return tr("ui.createdAlt");
  },
  get changed() {
    return tr("ui.changed");
  },
};
export const label = (key: string) => labels[key] ?? display(key);
export const show = (v: DataRow[string], key = "") => {
  if (v == null || v === "") return "—";
  if (typeof v === "boolean") return v ? tr("ui.yes") : tr("ui.no");
  if (Array.isArray(v)) return v.map((k) => label(String(k))).join(", ") || "—";
  if (key === "classification")
    return v === "missing"
      ? tr("ui.possibleOmission")
      : v === "review"
        ? tr("ui.review")
        : v === "negative"
          ? tr("ui.noIndicationAlt")
          : label(String(v));
  return ["signal", "confidence", "origin", "indicator"].includes(key)
    ? label(String(v))
    : typeof v === "number"
      ? v.toLocaleString(locale())
      : [
            "mode",
            "trace",
            "gaps",
            "issue",
            "field",
            "priority",
            "tests",
            "requirements",
            "reviewed",
            "review",
            "execution",
            "validity",
            "action",
          ].includes(key)
        ? String(v).split(" · ").map(display).join(" · ")
        : String(v);
};
function Review({ row }: { row: DataRow }) {
  const [comment, set] = useState(String(row.comment || ""));
  const client = useQueryClient();
  const change = useMutation({
    mutationFn: review,
    onSuccess: () => client.invalidateQueries({ queryKey: ["reports"] }),
  });
  return (
    <details>
      <summary>
        {tr("ui.reviewAlt")}
        {row.ticket}
      </summary>
      <div className="stack">
        <strong>
          {show(row.classification, "classification")} · {show(row.field)}
        </strong>
        <p>{row.reason}</p>
        <blockquote>{row.quote || tr("ui.noExcerpt")}</blockquote>
        <label>
          {tr("ui.comment")}
          <textarea
            value={comment}
            maxLength={1000}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <small>{tr("ui.thisReviewIsStoredLocally")}</small>
        {[true, false].map((confirmed) => (
          <button
            key={String(confirmed)}
            disabled={change.isPending}
            onClick={() =>
              change.mutate({ confirmed, id: Number(row.audit), comment })
            }
          >
            {confirmed ? tr("ui.confirmEscape") : tr("ui.dismissEscape")}
          </button>
        ))}
        {change.error && <span role="alert">{change.error.message}</span>}
        {change.isSuccess && <span role="status">{tr("ui.reviewSaved")}</span>}
      </div>
    </details>
  );
}
export function ReportTable({
  rows,
  name,
  url,
}: {
  rows: DataRow[];
  name: string;
  url: string;
}) {
  const [page, setPage] = useState(0);
  if (!rows.length) return <p>{tr("ui.noRecordsForThisSelection")}</p>;
  const columns = Object.keys(rows[0]).filter(
    (k) => k !== "order" && k !== "audit",
  );
  const last = Math.ceil(rows.length / 25) - 1;
  const current = Math.min(page, last);
  return (
    <>
      <div
        className="report-scroll"
        tabIndex={0}
        role="region"
        aria-label={label(name)}
      >
        <table>
          <thead>
            <tr>
              {rows[0].audit && <th>{tr("ui.validation")}</th>}
              {columns.map((k) => (
                <th key={k}>
                  {k === "score" && name === "tickets"
                    ? tr("ui.score")
                    : label(k)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(current * 25, current * 25 + 25).map((row, i) => (
              <tr key={String(row.audit ?? i)}>
                {row.audit && (
                  <td>
                    <Review row={row} />
                  </td>
                )}
                {columns.map((k) => {
                  const value = row[k];
                  const heat =
                    name === "products" &&
                    typeof value === "number" &&
                    ["requirements", "tests", "score"].includes(k);
                  return (
                    <td
                      key={k}
                      style={
                        heat
                          ? {
                              background:
                                "color-mix(in srgb, var(--accent) " +
                                Math.max(
                                  0,
                                  100 -
                                    Number(value) * (k === "score" ? 10 : 1),
                                ) *
                                  0.3 +
                                "%,var(--surface))",
                            }
                          : undefined
                      }
                    >
                      {k === "ticket" ? (
                        <a target="_blank" rel="noreferrer" href={url + value}>
                          #{value}
                        </a>
                      ) : k === "evaluation" ? (
                        <Link to={"/history/" + row.ticket + "/" + value}>
                          {tr("ui.open")}
                          {value}
                        </Link>
                      ) : (
                        show(value, k)
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {last > 0 && (
        <div className="row">
          <button disabled={!current} onClick={() => setPage(current - 1)}>
            {tr("ui.previous")}
          </button>
          {current + 1} / {last + 1}
          <button
            disabled={current === last}
            onClick={() => setPage(current + 1)}
          >
            {tr("ui.next")}
          </button>
        </div>
      )}
    </>
  );
}
