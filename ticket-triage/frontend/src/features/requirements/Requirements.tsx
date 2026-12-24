import type { Evaluation, RequirementReport } from '../../types';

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
        <small>Nenhuma regra documentada nas fontes consultadas.</small>
      )}
    </section>
  );
}

export function Requirements({
  report,
  documents,
}: {
  report: RequirementReport;
  documents: Evaluation['consulted_requirements'];
}) {
  const sources: Record<string, string> = {
    title: 'Título',
    description: 'Descrição',
    acceptance_criteria: 'Critérios de aceite',
    repro_steps: 'Reprodução',
    comments: 'Comentários',
    fix_description: 'Correção',
    root_cause_description: 'Causa raiz',
  };
  documents.forEach((doc, index) => {
    sources['DOC-' + (index + 1)] =
      doc.collection + (doc.page == null ? '' : ' · pág. ' + (doc.page + 1));
  });
  return (
    <div className="stack">
      <p className="muted">
        Minutas para validação humana. A classificação de safety é preliminar e
        não substitui a análise de segurança.
      </p>
      {!report.requirements.length && (
        <h3>Faltam informações para propor requisitos verificáveis.</h3>
      )}
      {report.clarification_questions.length > 0 && (
        <List
          title="Pontos a esclarecer"
          items={report.clarification_questions}
        />
      )}
      {report.requirements.map((item) => (
        <article className="evidence stack" key={item.identifier}>
          <div className="row">
            <strong>{item.identifier}</strong>
            <span className="badge neutral">{item.category}</span>
            <span
              className={
                'badge ' + (item.safety === 'Não' ? 'neutral' : 'amber')
              }
            >
              Safety · {item.safety}
            </span>
          </div>
          <section>
            <h3>{item.title}</h3>
            <p>{item.statement}</p>
          </section>
          <p>
            <strong>Justificativa</strong> · {item.rationale}
          </p>
          <p>
            <strong>Safety</strong> · {item.safety_rationale}
          </p>
          {item.safety_evidence && (
            <blockquote>{item.safety_evidence}</blockquote>
          )}
          <List title="Regras de negócio" items={item.business_rules} />
          <section>
            <h3>Verificação</h3>
            <strong>{item.verification_methods.join(' · ')}</strong>
            <p>{item.verification_strategy}</p>
          </section>
          <List title="Critérios de aceite" items={item.acceptance_criteria} />
          <details>
            <summary>Rastreabilidade e gestão</summary>
            <p>
              Ticket #{report.ticket_id} ·{' '}
              {[...new Set([item.ticket_source, ...item.source_ids])]
                .map((id) => sources[id] ?? id)
                .join(' · ')}
            </p>
            {Object.entries({
              'Requisito pai': item.parent,
              Alocação: item.allocation,
              Modos: item.modes.join(', '),
              Autor: item.author,
              Responsável: item.owner,
              'Organização verificadora': item.verification_organization,
              Prioridade: item.priority,
              Criticidade: item.criticality,
              'Risco de implementação': item.implementation_risk,
              'Verificação do requisito': item.verification_status,
              'Validação do requisito': item.validation_status,
            }).map(([key, value]) => (
              <p key={key}>
                <strong>{key}</strong> · {value || 'A definir'}
              </p>
            ))}
          </details>
        </article>
      ))}
    </div>
  );
}
