import { t as tr, locale, display, analysisLanguage } from "../../i18n";
import { Provenance } from "../batches/Plan";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { proposeCases, proposeRequirements } from "../../services/api";
import {
  RequirementCoverage,
  CoverageSummary,
} from "../requirements/RequirementCoverage";
import { Scenarios } from "../scenarios/Scenarios";
import { Requirements } from "../requirements/Requirements";
import { AdditionalCoverage } from "../test-cases/AdditionalCoverage";
import { TestCases } from "../test-cases/TestCases";
import { CheckCircle2, CircleHelp, RotateCcw } from "lucide-react";
import type { Check, Evaluation } from "../../types";
import {
  Tabs,
  TabsList,
  TabsContent,
  TabsTrigger,
} from "../../components/ui/tabs";
import { Download, External, Empty, Score } from "../../components/Common";
import { Defects } from "../defects/Defects";
import { date, parseAnalysis } from "../../utils";
export function checksFor(item: Evaluation): Check[] {
  if (item.requested_checks) {
    const selected = new Set(item.requested_checks);
    if (item.case_proposals) selected.add("additional_coverage");
    if (item.requirement_proposals) selected.add("requirement_review");
    return [...selected];
  }
  const checks: Check[] = [];
  if (item.case_proposals) checks.push("additional_coverage");
  if (item.requirement_proposals) checks.push("requirement_review");
  if (item.requirement_coverage) checks.push("requirements");
  if (item.consulted_requirements.length) checks.push("documents");
  if (
    item.test_case_analysis ||
    item.test_case_coverage ||
    item.consulted_test_cases.length
  )
    checks.push("test_cases");
  if (item.existing_defect_analysis || item.consulted_defects.length)
    checks.push("existing_defects");
  return checks;
}
const labels: Record<string, string> = {
  get ticket_type() {
    return tr("ui.type");
  },
  get state() {
    return tr("ui.state");
  },
  get priority() {
    return tr("ui.priority");
  },
  get assigned_to() {
    return tr("ui.assignedTo");
  },
  tags: "Tags",
  get story_points() {
    return tr("ui.points");
  },
  get description() {
    return tr("ui.description");
  },
  get repro_steps() {
    return tr("ui.reproduction");
  },
  get acceptance_criteria() {
    return tr("ui.acceptanceCriteria");
  },
  get fix_description() {
    return tr("ui.fix");
  },
  get root_cause_description() {
    return tr("ui.rootCause");
  },
  get comments() {
    return tr("ui.comments");
  },
  get revision() {
    return tr("ui.revisionAlt");
  },
};
const dimensions = [
  [
    "clarity",
    "Clareza",
    {
      get problem() {
        return tr("ui.problem");
      },
      get actual() {
        return tr("ui.currentBehavior");
      },
      get expected() {
        return tr("ui.expectedResult");
      },
    },
  ],
  [
    "acceptance",
    "Critérios de aceite",
    {
      get condition() {
        return tr("ui.condition");
      },
      get observable() {
        return tr("ui.verifiableResult");
      },
    },
  ],
  [
    "operation",
    "Contexto operacional",
    {
      get operation() {
        return tr("ui.operation");
      },
      get impact() {
        return tr("ui.impact");
      },
    },
  ],
  [
    "technical",
    "Contexto técnico",
    {
      get component() {
        return tr("ui.component");
      },
      get environment() {
        return tr("ui.environmentOrVersion");
      },
    },
  ],
  [
    "evidence",
    "Dependências e evidências",
    {
      get evidence() {
        return tr("ui.evidence");
      },
    },
  ],
] as const;

function QualityDetails({ item }: { item: Evaluation }) {
  const audit = item.quality_audit;
  if (!audit) return null;
  return (
    <details>
      <summary>{tr("ui.scoreBreakdown")}</summary>
      <div className="stack">
        {dimensions.map(([key, name, criteria]) => (
          <section key={key}>
            <div className="row between">
              <strong>{display(name)}</strong>
              <span className="badge neutral">
                {audit.points[key].toLocaleString(locale())} /{" "}
                {Object.keys(criteria).length}
              </span>
            </div>
            {Object.entries(criteria).map(([field, label]) => {
              const finding = audit.findings[field];
              const status = {
                present: tr("ui.present"),
                partial: tr("ui.partial"),
                absent: tr("ui.absent"),
              };
              return (
                <p key={field}>
                  <strong>{label}</strong> ·{" "}
                  {finding && typeof finding === "object"
                    ? [status[finding.status], finding.evidence]
                        .filter(Boolean)
                        .join(" · ")
                    : finding || tr("ui.notIdentifiedInTheSummary")}
                </p>
              );
            })}
          </section>
        ))}
        {audit.limits.map((limit) => (
          <p className="notice" key={limit}>
            {display(limit)}
          </p>
        ))}
        <details>
          <summary>{tr("ui.summaryUsedForEvaluation")}</summary>
          <p>{audit.summary}</p>
        </details>
        <small>
          {item.model} · {audit.prompt_version}
        </small>
      </div>
    </details>
  );
}

export function Result({
  item: i,
  historical = false,
  base,
  repeat,
}: {
  item: Evaluation;
  historical?: boolean;
  base: string;
  repeat?: (i: Evaluation) => void;
}) {
  const checks = checksFor(i),
    high = parseAnalysis(i.existing_defect_analysis).analysis.filter(
      (c) => c.similarity === "Alta",
    ).length;
  const client = useQueryClient();
  const additional = checks.includes("additional_coverage");
  const showCoverage =
    additional || (historical && checks.includes("test_cases"));
  const coverage = useQuery({
    queryKey: ["case-proposals", i.id],
    queryFn: async ({ signal }) => {
      const report = await proposeCases(i.id, signal);
      client.invalidateQueries({ queryKey: ["overview"] });
      client.invalidateQueries({ queryKey: ["versions", i.ticket_id] });
      return report;
    },
    enabled: additional && !historical && !i.case_proposals,
    staleTime: Infinity,
    retry: false,
    retryOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const report = i.case_proposals ?? coverage.data;
  const review = checks.includes("requirement_review");
  const requirements = useQuery({
    queryKey: ["requirement-proposals", i.id],
    queryFn: async ({ signal }) => {
      const data = await proposeRequirements(i.id, signal);
      client.invalidateQueries({ queryKey: ["overview"] });
      client.invalidateQueries({ queryKey: ["versions", i.ticket_id] });
      return data;
    },
    enabled: review && !historical && !i.requirement_proposals,
    staleTime: Infinity,
    retry: false,
    retryOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const proposal = i.requirement_proposals ?? requirements.data;
  return (
    <section className="panel result stack">
      <Provenance item={i} />
      <div className="row between">
        <External href={base && base + i.ticket_id}>
          <span className="ticket-id">#{i.ticket_id}</span>
        </External>
        <small>{date(i.evaluated_at)}</small>
      </div>
      <h2>{i.ticket_title || tr("ui.untitled")}</h2>
      <div className="row muted">
        {[
          i.ticket_type,
          i.ticket_state,
          analysisLanguage(
            i.artifacts?.quality?.language ?? i.analysis_language,
          ),
          i.artifacts?.quality &&
            `${tr("ui.artifactVersion")} ${i.artifacts.quality.version}`,
          i.original_ticket?.priority,
          i.duration_seconds != null
            ? Math.round(i.duration_seconds) + " s"
            : null,
          i.cache_hit == null
            ? null
            : i.cache_hit
              ? tr("ui.localCache")
              : "Azure DevOps",
        ]
          .filter(Boolean)
          .join(" · ")}
      </div>
      <div className="verdict">
        <Score score={i.score} />
        <div>
          <strong>{tr("ui.finalVerdict")}</strong>
          <p>{i.verdict}</p>
        </div>
      </div>
      <QualityDetails item={i} />
      <div className="row muted">
        {i.additional_questions.length} {tr("ui.openItemS")}{" "}
        {high > 0 && " · " + high + " " + tr("ui.withHighSimilarity")}
      </div>
      <Tabs
        defaultValue={
          additional ? "additional" : review ? "requirements" : "overview"
        }
        key={i.id}
      >
        <TabsList className="tabbar" aria-label={tr("ui.evaluationDetails")}>
          <TabsTrigger value="overview">{tr("ui.overview")}</TabsTrigger>
          <TabsTrigger value="scenarios">
            {tr("ui.scenariosAndTraceability")}
          </TabsTrigger>
          {(review || historical) && (
            <TabsTrigger value="requirements">
              {tr("ui.requirementsReview")}
            </TabsTrigger>
          )}
          {showCoverage && (
            <TabsTrigger value="additional">
              {tr("ui.additionalCoverage")}
            </TabsTrigger>
          )}
          {checks.includes("existing_defects") && (
            <TabsTrigger value="defects">
              {tr("ui.defectsAlt")}
              {i.consulted_defects.length})
            </TabsTrigger>
          )}
          {checks.includes("requirements") && (
            <TabsTrigger value="coverage">
              {tr("ui.requirementsCoverage")}
            </TabsTrigger>
          )}
          {checks.includes("test_cases") && (
            <TabsTrigger value="tests">
              {tr("ui.testsAlt")}
              {i.consulted_test_cases.length})
            </TabsTrigger>
          )}
          {checks.includes("documents") && (
            <TabsTrigger value="docs">
              {tr("ui.operatingModeDocumentsAlt")}
              {i.consulted_requirements.length})
            </TabsTrigger>
          )}
          <TabsTrigger value="ticket">{tr("ui.originalTicket")}</TabsTrigger>
        </TabsList>
        {showCoverage && (
          <TabsContent value="additional">
            {coverage.isFetching ? (
              <p role="status">{tr("ui.generatingAndReviewingTestCases")}</p>
            ) : report ? (
              <AdditionalCoverage report={report} />
            ) : historical && !coverage.isError ? (
              <div className="stack">
                <p>{tr("ui.noProposalsSavedForThisEvaluationGenerate")}</p>
                <button onClick={() => coverage.refetch()}>
                  {tr("ui.generateAndSaveProposals")}
                </button>
              </div>
            ) : (
              <div className="stack">
                <p role="alert">{tr("ui.couldNotGenerateOrReviewCasesThe")}</p>
                <button onClick={() => coverage.refetch()}>
                  {tr("ui.tryAgain")}
                </button>
              </div>
            )}
          </TabsContent>
        )}
        <TabsContent value="requirements">
          {proposal ? (
            <Requirements
              report={proposal}
              documents={i.consulted_requirements}
            />
          ) : requirements.isFetching ? (
            <p role="status">{tr("ui.draftingAndReviewingRequirements")}</p>
          ) : (
            <div className="stack">
              {requirements.isError ? (
                <p role="alert">
                  {tr("ui.couldNotReviewRequirementsTheEvaluationWas")}
                </p>
              ) : (
                <p>{tr("ui.noSavedProposalsGenerationWillUseThis")}</p>
              )}
              <button onClick={() => requirements.refetch()}>
                {requirements.isError
                  ? tr("ui.retryReview")
                  : tr("ui.generateAndSaveRequirements")}
              </button>
            </div>
          )}
        </TabsContent>
        <TabsContent value="scenarios">
          <Scenarios key={i.id} id={i.id} ticket={i.ticket_id} />
        </TabsContent>
        <TabsContent value="coverage">
          <RequirementCoverage item={i} />
        </TabsContent>
        <TabsContent value="overview">
          {i.requirement_coverage && <CoverageSummary item={i} />}
          <h3>{tr("ui.evaluation")}</h3>
          <p>{i.feedback}</p>
          {[i.strengths, i.additional_questions].map((items, k) => (
            <section key={k}>
              <h3>{k ? tr("ui.openItems") : tr("ui.strengths")}</h3>
              {items.length ? (
                items.map((s, n) => (
                  <div key={n} className="point">
                    {k ? (
                      <CircleHelp className="warn" />
                    ) : (
                      <CheckCircle2 className="accent" />
                    )}
                    {s}
                  </div>
                ))
              ) : (
                <small>{tr("ui.noItemsRecorded")}</small>
              )}
            </section>
          ))}
        </TabsContent>
        <TabsContent value="defects">
          <Defects item={i} />
        </TabsContent>
        <TabsContent value="tests">
          <TestCases item={i} />
        </TabsContent>
        <TabsContent value="docs">
          {i.consulted_requirements.length ? (
            i.consulted_requirements.map((r, n) => (
              <details key={n}>
                <summary>
                  {r.collection} ·{" "}
                  {r.page != null && r.page >= 0
                    ? tr("ui.page") + " " + (r.page + 1)
                    : tr("ui.pageUnknown")}
                </summary>
                <p>{r.content}</p>
              </details>
            ))
          ) : (
            <Empty>{tr("ui.noRequirementsRetrieved")}</Empty>
          )}
        </TabsContent>
        <TabsContent value="ticket">
          {i.original_ticket ? (
            Object.entries(labels).map(([key, name]) => {
              const v = i.original_ticket?.[key];
              return (
                v != null &&
                String(v) && (
                  <section key={key}>
                    <h3>{name}</h3>
                    <p>{Array.isArray(v) ? v.join("\n\n") : String(v)}</p>
                  </section>
                )
              );
            })
          ) : (
            <>
              <small>{tr("ui.thisRecordPredatesFullTicketCapture")}</small>
              <p>{i.ticket_description}</p>
            </>
          )}
        </TabsContent>
      </Tabs>
      <div className="row">
        <Download
          value={{
            ...i,
            case_proposals: report,
            requirement_proposals: proposal,
          }}
          name={"ticket-" + i.ticket_id}
        />
        {repeat && (
          <button onClick={() => repeat(i)}>
            <RotateCcw />
            {tr("ui.reevaluate")}
          </button>
        )}
      </div>
    </section>
  );
}
