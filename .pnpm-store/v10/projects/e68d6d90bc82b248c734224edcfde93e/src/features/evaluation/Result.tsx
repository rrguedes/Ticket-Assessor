import {Provenance} from '../batches/Plan';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { proposeCases, proposeRequirements } from '../../services/api';
import { RequirementCoverage, CoverageSummary } from '../requirements/RequirementCoverage';
import { Scenarios } from '../scenarios/Scenarios';
import { Requirements } from '../requirements/Requirements';
import { AdditionalCoverage } from '../test-cases/AdditionalCoverage';
import { TestCases } from '../test-cases/TestCases';
import { CheckCircle2, CircleHelp, RotateCcw } from 'lucide-react';
import type { Check, Evaluation } from '../../types';
import {
  Tabs,
  TabsList,
  TabsContent,
  TabsTrigger,
} from '../../components/ui/tabs';
import { Download, External, Empty, Score } from '../../components/Common';
import { Defects } from '../defects/Defects';
import { date, parseAnalysis } from '../../utils';
export function checksFor(item: Evaluation): Check[] {
  if (item.requested_checks) {
    const selected = new Set(item.requested_checks);
    if (item.case_proposals) selected.add('additional_coverage');
    if (item.requirement_proposals) selected.add('requirement_review');
    return [...selected];
  }
  const checks: Check[] = [];
  if (item.case_proposals) checks.push('additional_coverage');
  if (item.requirement_proposals) checks.push('requirement_review');
  if (item.requirement_coverage) checks.push('requirements');
  if (item.consulted_requirements.length) checks.push('documents');
  if (
    item.test_case_analysis ||
    item.test_case_coverage ||
    item.consulted_test_cases.length
  )
    checks.push('test_cases');
  if (item.existing_defect_analysis || item.consulted_defects.length)
    checks.push('existing_defects');
  return checks;
}
const labels: Record<string, string> = {
  ticket_type: 'Tipo',
  state: 'Estado',
  priority: 'Prioridade',
  assigned_to: 'Responsável',
  tags: 'Tags',
  story_points: 'Pontos',
  description: 'Descrição',
  repro_steps: 'Reprodução',
  acceptance_criteria: 'Critérios de aceite',
  fix_description: 'Correção',
  root_cause_description: 'Causa raiz',
  comments: 'Comentários',
  revision: 'Revisão',
};
const dimensions = [
  [
    'clarity',
    'Clareza',
    {
      problem: 'Problema',
      actual: 'Situação atual',
      expected: 'Resultado esperado',
    },
  ],
  [
    'acceptance',
    'Critérios de aceite',
    { condition: 'Condição', observable: 'Resultado verificável' },
  ],
  [
    'operation',
    'Contexto operacional',
    { operation: 'Operação', impact: 'Impacto' },
  ],
  [
    'technical',
    'Contexto técnico',
    { component: 'Componente', environment: 'Ambiente ou versão' },
  ],
  ['evidence', 'Dependências e evidências', { evidence: 'Evidência' }],
] as const;

function QualityDetails({ item }: { item: Evaluation }) {
  const audit = item.quality_audit;
  if (!audit) return null;
  return (
    <details>
      <summary>Composição da nota</summary>
      <div className="stack">
        {dimensions.map(([key, name, criteria]) => (
          <section key={key}>
            <div className="row between">
              <strong>{name}</strong>
              <span className="badge neutral">
                {audit.points[key].toLocaleString('pt-BR')} /{' '}
                {Object.keys(criteria).length}
              </span>
            </div>
            {Object.entries(criteria).map(([field, label]) => {
              const finding = audit.findings[field];
              const status = {
                present: 'Presente',
                partial: 'Parcial',
                absent: 'Ausente',
              };
              return (
                <p key={field}>
                  <strong>{label}</strong> ·{' '}
                  {finding && typeof finding === 'object'
                    ? [status[finding.status], finding.evidence]
                        .filter(Boolean)
                        .join(' · ')
                    : finding || 'Não identificado no resumo'}
                </p>
              );
            })}
          </section>
        ))}
        {audit.limits.map((limit) => (
          <p className="notice" key={limit}>
            {limit}
          </p>
        ))}
        <details>
          <summary>Resumo usado na avaliação</summary>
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
      (c) => c.similarity === 'Alta',
    ).length;
  const client = useQueryClient();
  const additional = checks.includes('additional_coverage');
  const showCoverage =
    additional || (historical && checks.includes('test_cases'));
  const coverage = useQuery({
    queryKey: ['case-proposals', i.id],
    queryFn: async ({ signal }) => {
      const report = await proposeCases(i.id, signal);
      client.invalidateQueries({ queryKey: ['overview'] });
      client.invalidateQueries({ queryKey: ['versions', i.ticket_id] });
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
  const review = checks.includes('requirement_review');
  const requirements = useQuery({
    queryKey: ['requirement-proposals', i.id],
    queryFn: async ({ signal }) => {
      const data = await proposeRequirements(i.id, signal);
      client.invalidateQueries({ queryKey: ['overview'] });
      client.invalidateQueries({ queryKey: ['versions', i.ticket_id] });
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
      <Provenance item={i}/>
      <div className="row between">
        <External href={base && base + i.ticket_id}>
          <span className="ticket-id">#{i.ticket_id}</span>
        </External>
        <small>{date(i.evaluated_at)}</small>
      </div>
      <h2>{i.ticket_title || 'Sem título'}</h2>
      <div className="row muted">
        {[
          i.ticket_type,
          i.ticket_state,
          i.original_ticket?.priority,
          i.duration_seconds != null
            ? Math.round(i.duration_seconds) + ' s'
            : null,
          i.cache_hit == null
            ? null
            : i.cache_hit
              ? 'Cache local'
              : 'Azure DevOps',
        ]
          .filter(Boolean)
          .join(' · ')}
      </div>
      <div className="verdict">
        <Score score={i.score} />
        <div>
          <strong>Veredito final</strong>
          <p>{i.verdict}</p>
        </div>
      </div>
      <QualityDetails item={i} />
      <div className="row muted">
        {i.additional_questions.length} pendência(s){' '}
        {high > 0 && ' · ' + high + ' com alta similaridade'}
      </div>
      <Tabs
        defaultValue={
          additional ? 'additional' : review ? 'requirements' : 'overview'
        }
        key={i.id}
      >
        <TabsList className="tabbar" aria-label="Detalhes da avaliação">
          <TabsTrigger value="overview">Visão geral</TabsTrigger>
          <TabsTrigger value="scenarios">Cenários e rastreabilidade</TabsTrigger>
          {(review || historical) && (
            <TabsTrigger value="requirements">
              Revisão de requisitos
            </TabsTrigger>
          )}
          {showCoverage && (
            <TabsTrigger value="additional">Cobertura adicional</TabsTrigger>
          )}
          {checks.includes('existing_defects') && (
            <TabsTrigger value="defects">
              Defeitos ({i.consulted_defects.length})
            </TabsTrigger>
          )}
          {checks.includes('requirements') && (
            <TabsTrigger value="coverage">Cobertura de requisitos</TabsTrigger>
          )}
          {checks.includes('test_cases') && (
            <TabsTrigger value="tests">
              Testes ({i.consulted_test_cases.length})
            </TabsTrigger>
          )}
          {checks.includes('documents') && (
            <TabsTrigger value="docs">
              Documentos de modos de operação ({i.consulted_requirements.length}
              )
            </TabsTrigger>
          )}
          <TabsTrigger value="ticket">Ticket original</TabsTrigger>
        </TabsList>
        {showCoverage && (
          <TabsContent value="additional">
            {coverage.isFetching ? (
              <p role="status">Gerando e revisando casos de teste…</p>
            ) : report ? (
              <AdditionalCoverage report={report} />
            ) : historical && !coverage.isError ? (
              <div className="stack">
                <p>
                  Não há propostas salvas nesta avaliação. Você pode gerar novos
                  casos com os dados registrados na época.
                </p>
                <button onClick={() => coverage.refetch()}>
                  Gerar e salvar propostas
                </button>
              </div>
            ) : (
              <div className="stack">
                <p role="alert">
                  Não foi possível gerar ou revisar os casos. A avaliação foi
                  salva.
                </p>
                <button onClick={() => coverage.refetch()}>
                  Tentar novamente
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
            <p role="status">Elaborando e revisando requisitos…</p>
          ) : (
            <div className="stack">
              {requirements.isError ? (
                <p role="alert">
                  Não foi possível revisar os requisitos. A avaliação foi
                  preservada.
                </p>
              ) : (
                <p>
                  Nenhuma proposta salva. A geração usará os dados desta
                  avaliação.
                </p>
              )}
              <button onClick={() => requirements.refetch()}>
                {requirements.isError
                  ? 'Tentar revisar novamente'
                  : 'Gerar e salvar requisitos'}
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
          <h3>Avaliação</h3>
          <p>{i.feedback}</p>
          {[i.strengths, i.additional_questions].map((items, k) => (
            <section key={k}>
              <h3>{k ? 'Pendências' : 'Pontos positivos'}</h3>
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
                <small>Nenhum item registrado.</small>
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
                  {r.collection} ·{' '}
                  {r.page != null && r.page >= 0
                    ? 'Página ' + (r.page + 1)
                    : 'Página não informada'}
                </summary>
                <p>{r.content}</p>
              </details>
            ))
          ) : (
            <Empty>Nenhum requisito recuperado.</Empty>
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
                    <p>{Array.isArray(v) ? v.join('\n\n') : String(v)}</p>
                  </section>
                )
              );
            })
          ) : (
            <>
              <small>Registro anterior à captura completa do ticket.</small>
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
          name={'ticket-' + i.ticket_id}
        />
        {repeat && (
          <button onClick={() => repeat(i)}>
            <RotateCcw />
            Reavaliar
          </button>
        )}
      </div>
    </section>
  );
}
