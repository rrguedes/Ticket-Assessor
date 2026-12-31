import { t as tr, display } from "../i18n";
import { useEffect, useState } from "react";
import {
  ArrowRight,
  BookOpen,
  Bug,
  Check,
  CheckCircle2,
  ClipboardCheck,
  CodeXml,
  FilePenLine,
  FlaskConical,
  LoaderCircle,
  ScanLine,
} from "lucide-react";
import { Records } from "../features/history/History";
import { IndividualPlan } from "../features/batches/Plan";
import { TicketSearch } from "../features/evaluation/TicketSearch";
import { Result } from "../features/evaluation/Result";
import type { useEvaluation } from "../features/evaluation/useEvaluation";
import type { Check as Option, Evaluation, Row } from "../types";
export const options = [
  ["documents", "Documentos de modos de operação", "Modos TWC e CBL", BookOpen],
  [
    "requirements",
    "Cobertura de requisitos",
    "Requisitos do Azure DevOps",
    ScanLine,
  ],
  ["test_cases", "Casos de teste", "Cobertura de QA", ClipboardCheck],
  ["existing_defects", "Defeitos similares", "Possíveis duplicidades", Bug],
  [
    "additional_coverage",
    "Cobertura adicional",
    "Consulta testes existentes, propõe novos casos e revisa cada proposta",
    FlaskConical,
  ],
  [
    "requirement_review",
    "Revisão de requisitos",
    "Requisitos, regras de negócio e critérios de aceite",
    FilePenLine,
  ],
] as const;
export function Options({
  value,
  change,
}: {
  value: Option[];
  change: (c: Option[]) => void;
}) {
  return (
    <div className="choices">
      {options.map(([key, label, desc, Icon]) => (
        <label
          key={key}
          className={value.includes(key) ? "choice active" : "choice"}
        >
          <input
            type="checkbox"
            checked={value.includes(key)}
            onChange={(e) =>
              change(
                e.target.checked
                  ? [...value, key]
                  : value.filter((x) => x !== key),
              )
            }
          />
          <span className="tile">
            <Icon />
          </span>
          <span>
            <strong>{display(label)}</strong>
            <small>{display(desc)}</small>
          </span>
          <span className="tick">{value.includes(key) && <Check />}</span>
        </label>
      ))}
    </div>
  );
}
function Timer({ start }: { start: number }) {
  const [now, set] = useState(Date.now);
  useEffect(() => {
    const id = setInterval(() => set(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const seconds = Math.max(0, Math.floor((now - start) / 1000));
  return (
    <time>
      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
    </time>
  );
}
export function Evaluate({
  task,
  id,
  setId,
  checks,
  setChecks,
  rows,
  base,
  repeat,
}: {
  task: ReturnType<typeof useEvaluation>;
  id: string;
  setId: (id: string) => void;
  checks: Option[];
  setChecks: (c: Option[]) => void;
  rows: Row[];
  base: string;
  repeat: (item: Evaluation) => void;
}) {
  return (
    <div className="home stack">
      <div>
        <h1>{tr("ui.evaluateTicket")}</h1>
        <p className="muted">{tr("ui.assessTheQualityOfAnAzureDevOps")}</p>
      </div>
      <form
        className="panel entry"
        onSubmit={(e) => {
          e.preventDefault();
          task.run(id, checks);
        }}
      >
        <fieldset disabled={!!task.started}>
          <label className="fieldLabel" htmlFor="ticket">
            {tr("ui.ticketNumberOrTitle")}
          </label>
          <div className="entryRow">
            <TicketSearch value={id} onChange={setId} rows={rows} />
            <button className="primary">
              {task.started ? (
                <>
                  <LoaderCircle className="spin" />
                  {tr("ui.analyzingAlt")}
                </>
              ) : (
                <>
                  <ScanLine />
                  {tr("ui.evaluateTicket")}
                  <ArrowRight />
                </>
              )}
            </button>
            <button type="button" className="automation" disabled>
              <CodeXml />
              <span>
                {tr("ui.createAutomatedTests")}
                <small>{tr("ui.comingSoon")}</small>
              </span>
            </button>
          </div>
          <div className="fieldLabel">
            {tr("ui.additionalChecks")} <small>{tr("ui.optional")}</small>
          </div>
          <Options value={checks} change={setChecks} />
          <IndividualPlan
            id={id}
            selected={checks}
            update={() => task.run(id, checks, true)}
          />
        </fieldset>
      </form>
      {task.error && (
        <p className="notice" role="alert">
          {task.error}
        </p>
      )}
      {task.started ? (
        <section className="panel padded stack">
          <div className="row between">
            <h2>
              {tr("ui.analyzingAltAlt")}
              {id}
            </h2>
            <Timer start={task.started} />
            <button onClick={task.cancel}>{tr("ui.cancel")}</button>
          </div>
          <div aria-live="polite">
            {task.steps.map((s, n) => (
              <div className="point" key={n}>
                {n === task.steps.length - 1 ? (
                  <LoaderCircle className="spin" />
                ) : (
                  <CheckCircle2 className="accent" />
                )}
                {s}
              </div>
            ))}
          </div>
          <p>{task.preview}</p>
        </section>
      ) : task.item ? (
        <Result item={task.item} base={base} repeat={repeat} />
      ) : (
        <section className="panel">
          <Records rows={rows.slice(0, 5)} recent />
        </section>
      )}
    </div>
  );
}
