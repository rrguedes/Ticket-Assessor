import { useQuery } from '@tanstack/react-query';
import { proposeCases } from '../../services/api';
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
  if (item.requested_checks) return item.requested_checks;
  const checks: Check[] = [];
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
export function Result({
  item: i,
  base,
  repeat,
}: {
  item: Evaluation;
  base: string;
  repeat?: (i: Evaluation) => void;
}) {
  const checks = checksFor(i),
    high = parseAnalysis(i.existing_defect_analysis).analysis.filter(
      (c) => c.similarity === 'Alta',
    ).length;
  const additional = checks.includes('additional_coverage');
  const coverage = useQuery({
    queryKey: ['case-proposals', i.id],
    queryFn: ({ signal }) => proposeCases(i.id, signal),
    enabled: additional,
    staleTime: Infinity,
    retry: false,
    retryOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  return (
    <section className="panel result stack">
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
      <div className="row muted">
        {i.additional_questions.length} pendência(s){' '}
        {high > 0 && ' · ' + high + ' com alta similaridade'}
      </div>
      <Tabs defaultValue={additional ? 'additional' : 'overview'} key={i.id}>
        <TabsList className="tabbar" aria-label="Detalhes da avaliação">
          <TabsTrigger value="overview">Visão geral</TabsTrigger>
          {additional && (
            <TabsTrigger value="additional">Cobertura adicional</TabsTrigger>
          )}
          {checks.includes('existing_defects') && (
            <TabsTrigger value="defects">
              Defeitos ({i.consulted_defects.length})
            </TabsTrigger>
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
        {additional && (
          <TabsContent value="additional">
            {coverage.isFetching ? (
              <p role="status">Gerando e revisando casos de teste…</p>
            ) : coverage.data ? (
              <AdditionalCoverage report={coverage.data} />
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
        <TabsContent value="overview">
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
        <Download value={i} name={'ticket-' + i.ticket_id} />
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
