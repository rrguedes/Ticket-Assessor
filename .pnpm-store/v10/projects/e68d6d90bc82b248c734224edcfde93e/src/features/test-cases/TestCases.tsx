import { t as tr, display } from "../../i18n";
import { CheckCircle2, CircleAlert } from "lucide-react";
import { Empty, External } from "../../components/Common";
import type { Coverage, Evaluation } from "../../types";
import { artifactLabel } from "../../utils";

const colors: Record<Coverage, string> = {
  Total: "green",
  Parcial: "amber",
  "Não identificada": "red",
  Inconclusiva: "neutral",
};
const rank = { Alta: 0, Média: 1, Baixa: 2 };
function Findings({
  items,
  gaps = false,
}: {
  items: string[];
  gaps?: boolean;
}) {
  if (!items.length) return null;
  return (
    <section>
      <h3>{gaps ? tr("ui.coverageGaps") : tr("ui.coveredScenarios")}</h3>
      {items.map((value, index) => (
        <div key={index} className="point">
          {gaps ? (
            <CircleAlert className="warn" />
          ) : (
            <CheckCircle2 className="accent" />
          )}
          {value}
        </div>
      ))}
    </section>
  );
}
export function TestCases({ item }: { item: Evaluation }) {
  const report = item.test_case_analysis;
  const rows = item.consulted_test_cases
    .map((test) => ({
      test,
      comparison: report?.analysis.find((c) => c.test_case_id === test.case_id),
    }))
    .sort(
      (a, b) =>
        (a.comparison ? rank[a.comparison.similarity] : 3) -
        (b.comparison ? rank[b.comparison.similarity] : 3),
    );
  return (
    <div className="stack">
      {(report || item.test_case_coverage || item.artifacts?.test_cases) && (
        <small>{artifactLabel(item.artifacts?.test_cases)}</small>
      )}
      {report ? (
        <section className="evidence stack">
          <div className="row">
            <strong>{tr("ui.overallCoverage")}</strong>
            <span className={"badge " + colors[report.overall_coverage]}>
              {display(report.overall_coverage)}
            </span>
          </div>
          <p>{report.conclusion}</p>
          {report.analysis.length > 0 && (
            <div className="row">
              <small>
                {tr("ui.analyzedCases")} {report.analysis.length}
              </small>
              {(Object.keys(colors) as Coverage[]).map((level) => {
                const count = report.analysis.filter(
                  (c) => c.coverage === level,
                ).length;
                return count ? (
                  <small key={level}>
                    {level}: {count}
                  </small>
                ) : null;
              })}
            </div>
          )}
        </section>
      ) : (
        item.test_case_coverage && (
          <p className="notice">{item.test_case_coverage}</p>
        )
      )}
      {rows.map(({ test, comparison: c }) => (
        <article key={test.case_id} className="evidence">
          <div className="row between">
            <External href={test.url}>
              <span className="ticket-id">#{test.case_id}</span>
            </External>
            <small>{test.products.join(" · ")}</small>
          </div>
          <h3>{test.title}</h3>
          {c && (
            <>
              <div className="row">
                <span
                  className={
                    "badge " + ["green", "amber", "neutral"][rank[c.similarity]]
                  }
                >
                  {display(c.similarity)} {tr("ui.similarity")}
                </span>
                <span className={"badge " + colors[c.coverage]}>
                  {tr("ui.coverageAlt")} {display(c.coverage)}
                </span>
              </div>
              <details open={c.similarity === "Alta" || c.coverage === "Total"}>
                <summary>{tr("ui.coverageAnalysis")}</summary>
                <p>{c.justification}</p>
                <Findings items={c.covered_scenarios} />
                <Findings items={c.coverage_gaps} gaps />
              </details>
            </>
          )}
          <details>
            <summary>{tr("ui.originalTestCase")}</summary>
            <p>{test.content}</p>
          </details>
        </article>
      ))}
      {!rows.length && !report && <Empty>{tr("ui.noCasesRetrieved")}</Empty>}
    </div>
  );
}
