import { t as tr, display } from "../../i18n";
import type { Evaluation } from "../../types";
import { artifactLabel, date, parseAnalysis } from "../../utils";
import { External, Empty } from "../../components/Common";
const rank = { Alta: 0, Média: 1, Baixa: 2 };
export function Defects({ item }: { item: Evaluation }) {
  const { analysis, conclusion } = parseAnalysis(item.existing_defect_analysis);
  const rows = item.consulted_defects
    .map((d) => ({ d, c: analysis.find((x) => x.defect_id === d.defect_id) }))
    .sort(
      (a, b) =>
        (a.c ? rank[a.c.similarity] : 3) - (b.c ? rank[b.c.similarity] : 3),
    );
  return (
    <div className="stack">
      {(item.existing_defect_analysis || item.artifacts?.existing_defects) && (
        <small>{artifactLabel(item.artifacts?.existing_defects)}</small>
      )}
      {conclusion && <p className="notice">{conclusion}</p>}
      {rows.map(({ d, c }) => (
        <article className="evidence" key={d.project + d.defect_id}>
          <div className="row between">
            {c && (
              <span
                className={
                  "badge " + ["red", "amber", "green"][rank[c.similarity]]
                }
              >
                {display(c.similarity)} {tr("ui.similarity")}
              </span>
            )}
            <External href={d.url}>
              {d.project} <span className="ticket-id">#{d.defect_id}</span>
            </External>
          </div>
          <h3>{d.title}</h3>
          <small>
            {tr("ui.priority")} {d.priority || "—"} · {d.state}{" "}
            {tr("ui.created")} {date(d.created_at)}
          </small>
          {c && (
            <details open={c.similarity === "Alta"}>
              <summary>{tr("ui.similarityAnalysis")}</summary>
              <strong>{tr("ui.rationale")}</strong>
              <p>{c.justification}</p>
              <strong>{tr("ui.differences")}</strong>
              <p>{c.differences}</p>
            </details>
          )}
          <details>
            <summary>{tr("ui.originalTicket")}</summary>
            <p>{d.content}</p>
          </details>
        </article>
      ))}
      {!rows.length && !conclusion && (
        <Empty>{tr("ui.noSimilarDefectsFound")}</Empty>
      )}
    </div>
  );
}
