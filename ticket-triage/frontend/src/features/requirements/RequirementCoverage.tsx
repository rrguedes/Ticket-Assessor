import { t as tr, display } from "../../i18n";
import { External } from "../../components/Common";
import type { Evaluation } from "../../types";
import { artifactLabel } from "../../utils";

const statuses = {
  covered: ["Coberto", "green"],
  partially_covered: ["Parcial", "amber"],
  not_covered: ["Cobertura não identificada", "red"],
  inconclusive: ["Inconclusivo", "neutral"],
};

export function CoverageSummary({ item }: { item: Evaluation }) {
  const report = item.requirement_coverage;
  if (!report)
    return <p className="notice">{tr("ui.requirementsAnalysisUnavailable")}</p>;
  const [label, color] = statuses[report.status];
  const tests = item.test_case_analysis?.overall_coverage;
  return (
    <section className="evidence stack">
      <div className="row">
        <strong>{tr("ui.requirementsCoverage")}</strong>
        <span className={"badge " + color}>{display(label)}</span>
      </div>
      <small>{artifactLabel(item.artifacts?.requirements)}</small>
      <p>{report.summary}</p>
      <small>
        {tr("ui.limitedToRetrievedExcerpts")}
        {report.candidates.length}).
      </small>
      {tests && (
        <strong>
          {tr("ui.testCoverage")} {display(tests)}
        </strong>
      )}
    </section>
  );
}

export function RequirementCoverage({ item }: { item: Evaluation }) {
  const report = item.requirement_coverage;
  return (
    <div className="stack">
      <CoverageSummary item={item} />
      {report?.gaps.map((gap, index) => (
        <section className="evidence stack" key={index}>
          <h3>
            {tr("ui.gap")} {index + 1}
          </h3>
          <strong>{gap.description}</strong>
          <p>{gap.recommendation}</p>
        </section>
      ))}
      {report?.candidates.map((candidate) => {
        const evidence = report.requirements.find(
          (r) => r.requirement_id === candidate.requirement_id,
        );
        return (
          <article className="evidence stack" key={candidate.requirement_id}>
            <External href={candidate.url}>
              #{candidate.requirement_id} · {candidate.title}
            </External>
            <small>
              {candidate.project} · {candidate.hierarchy} ·{" "}
              {candidate.requirement_type} · {candidate.state} · rev.{" "}
              {candidate.revision}
            </small>
            {evidence && (
              <>
                <blockquote>{evidence.evidence}</blockquote>
                <p>{evidence.justification}</p>
              </>
            )}
            <details>
              <summary>{tr("ui.retrievedExcerpt")}</summary>
              <p>{candidate.content}</p>
            </details>
          </article>
        );
      })}
    </div>
  );
}
