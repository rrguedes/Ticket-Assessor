import { t as tr } from "../../i18n";
import type { ReviewedProposals } from "../../types";
import { artifactLabel } from "../../utils";

function Notes({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <section>
      <h3>{title}</h3>
      {items.map((text, index) => (
        <p className="point" key={index}>
          • {text}
        </p>
      ))}
    </section>
  );
}

export function AdditionalCoverage({ report }: { report: ReviewedProposals }) {
  const { cases, rationale, clarification_questions } = report.proposals;
  return (
    <div className="stack">
      <small>{artifactLabel(report.artifact)}</small>
      <section>
        <h3>
          {cases.length
            ? tr("ui.proposedCases") + cases.length + ")"
            : tr("ui.noNewCasesSuggested")}
        </h3>
        <p>{rationale}</p>
        <small>{tr("ui.resultSavedInThisEvaluationSHistory")}</small>
      </section>
      <Notes
        title={tr("ui.questionsToClarify")}
        items={clarification_questions}
      />
      {cases.map((item, index) => {
        return (
          <article className="evidence stack" key={item.title}>
            <section>
              <h3>
                {index + 1}. {item.title}
              </h3>
              {report.unreviewed_cases?.includes(index + 1) && (
                <p className="notice">
                  {tr("ui.originalProposalReviewUnavailable")}
                </p>
              )}
              <p>{item.objective}</p>
            </section>
            <Notes title={tr("ui.preconditions")} items={item.preconditions} />
            {item.steps.map((step) => (
              <section key={step.test_step}>
                <strong>
                  {tr("ui.step")} {step.test_step}
                </strong>
                <p>{step.step_action}</p>
                <p>
                  <strong>{tr("ui.expectedResult")}</strong> ·{" "}
                  {step.step_expected}
                </p>
              </section>
            ))}
          </article>
        );
      })}
    </div>
  );
}
