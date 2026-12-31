import { t as tr, display } from "../../i18n";
import type { Evaluation, RequirementReport } from "../../types";
import { artifactLabel } from "../../utils";

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <section>
      <h3>{title}</h3>
      {items.length ? (
        items.map((item, index) => (
          <p className="point" key={index}>
            {index + 1}. {item}
          </p>
        ))
      ) : (
        <small>{tr("ui.noDocumentedRuleInTheConsultedSources")}</small>
      )}
    </section>
  );
}

export function Requirements({
  report,
  documents,
}: {
  report: RequirementReport;
  documents: Evaluation["consulted_requirements"];
}) {
  const sources: Record<string, string> = {
    title: tr("ui.title"),
    description: tr("ui.description"),
    acceptance_criteria: tr("ui.acceptanceCriteria"),
    repro_steps: tr("ui.reproduction"),
    comments: tr("ui.comments"),
    fix_description: tr("ui.fix"),
    root_cause_description: tr("ui.rootCause"),
  };
  documents.forEach((doc, index) => {
    sources["DOC-" + (index + 1)] =
      doc.collection +
      (doc.page == null ? "" : tr("ui.p") + " " + (doc.page + 1));
  });
  return (
    <div className="stack">
      <small>{artifactLabel(report.artifact)}</small>
      <p className="muted">
        {tr("ui.draftsForHumanValidationPreliminarySafetyClassification")}
      </p>
      {!report.requirements.length && (
        <h3>{tr("ui.moreInformationIsNeededToProposeVerifiable")}</h3>
      )}
      {report.clarification_questions.length > 0 && (
        <List
          title={tr("ui.questionsToClarify")}
          items={report.clarification_questions}
        />
      )}
      {report.requirements.map((item) => (
        <article className="evidence stack" key={item.identifier}>
          <div className="row">
            <strong>{item.identifier}</strong>
            <span className="badge neutral">{display(item.category)}</span>
            <span
              className={
                "badge " + (item.safety === "Não" ? "neutral" : "amber")
              }
            >
              Safety · {display(item.safety)}
            </span>
          </div>
          <section>
            <h3>{item.title}</h3>
            <p>{item.statement}</p>
          </section>
          <p>
            <strong>{tr("ui.rationale")}</strong> · {item.rationale}
          </p>
          <p>
            <strong>Safety</strong> · {item.safety_rationale}
          </p>
          {item.safety_evidence && (
            <blockquote>{item.safety_evidence}</blockquote>
          )}
          <List title={tr("ui.businessRules")} items={item.business_rules} />
          <section>
            <h3>{tr("ui.verification")}</h3>
            <strong>
              {item.verification_methods.map(display).join(" · ")}
            </strong>
            <p>{item.verification_strategy}</p>
          </section>
          <List
            title={tr("ui.acceptanceCriteria")}
            items={item.acceptance_criteria}
          />
          <details>
            <summary>{tr("ui.traceabilityAndManagement")}</summary>
            <p>
              Ticket #{report.ticket_id} ·{" "}
              {[...new Set([item.ticket_source, ...item.source_ids])]
                .map((id) => sources[id] ?? id)
                .join(" · ")}
            </p>
            {Object.entries({
              "Requisito pai": item.parent,
              Alocação: item.allocation,
              Modos: item.modes.join(", "),
              Autor: item.author,
              Responsável: item.owner,
              "Organização verificadora": item.verification_organization,
              Prioridade: item.priority,
              Criticidade: item.criticality,
              "Risco de implementação": item.implementation_risk,
              "Verificação do requisito": item.verification_status,
              "Validação do requisito": item.validation_status,
            }).map(([key, value]) => (
              <p key={key}>
                <strong>{display(key)}</strong> ·{" "}
                {value
                  ? key.endsWith("do requisito")
                    ? display(value)
                    : value
                  : tr("ui.toBeDefined")}
              </p>
            ))}
          </details>
        </article>
      ))}
    </div>
  );
}
