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
          Propostas temporárias, sem publicação no Azure DevOps ou gravação no
          histórico.
        </small>
      </section>
      <Notes title="Pontos a esclarecer" items={clarification_questions} />
      {cases.map((item, index) => {
        const review = report.reviews.find((r) => r.case_number === index + 1);
        return (
          <article className="evidence stack" key={item.title}>
            <section>
              <h3>
                {index + 1}. {item.title}
              </h3>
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
            {review && (
              <section>
                <h3>Revisão do caso</h3>
                <p>{review.assessment}</p>
                <Notes
                  title="Melhorias sugeridas"
                  items={review.improvements}
                />
              </section>
            )}
          </article>
        );
      })}
    </div>
  );
}
