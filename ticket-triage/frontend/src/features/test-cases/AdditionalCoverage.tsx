import type { ReviewedProposals } from '../../types';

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
      <section>
        <h3>
          {cases.length
            ? 'Casos propostos (' + cases.length + ')'
            : 'Nenhum novo caso sugerido'}
        </h3>
        <p>{rationale}</p>
        <small>
          Resultado salvo no histórico desta avaliação, sem publicação no Azure
          DevOps.
        </small>
      </section>
      <Notes title="Pontos a esclarecer" items={clarification_questions} />
      {cases.map((item, index) => {
        return (
          <article className="evidence stack" key={item.title}>
            <section>
              <h3>
                {index + 1}. {item.title}
              </h3>
              {report.unreviewed_cases?.includes(index + 1) && (
                <p className="notice">
                  Proposta original · Revisão indisponível
                </p>
              )}
              <p>{item.objective}</p>
            </section>
            <Notes title="Pré-condições" items={item.preconditions} />
            {item.steps.map((step) => (
              <section key={step.test_step}>
                <strong>Passo {step.test_step}</strong>
                <p>{step.step_action}</p>
                <p>
                  <strong>Resultado esperado</strong> · {step.step_expected}
                </p>
              </section>
            ))}
          </article>
        );
      })}
    </div>
  );
}
