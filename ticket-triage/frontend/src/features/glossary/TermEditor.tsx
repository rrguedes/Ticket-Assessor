import { t as tr } from "../../i18n";
import { useState } from "react";
import type {
  Entry,
  Definition,
  changeGlossary,
} from "../../services/glossary";

type Props = {
  entry?: Entry;
  project: string;
  busy: boolean;
  cancel: () => void;
  save: (change: Parameters<typeof changeGlossary>[0]) => void;
};
function list(text: string) {
  return [
    ...new Set(
      text
        .split(";")
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  ];
}
const confidence: Record<string, string> = {
  get low() {
    return tr("ui.low");
  },
  get medium() {
    return tr("ui.medium");
  },
  get high() {
    return tr("ui.high");
  },
};
export function TermEditor({ entry, project, busy, cancel, save }: Props) {
  const [approve, setApprove] = useState(false);
  const initial = entry?.draft;
  return (
    <form
      className="stack evidence scenario-form"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const field = (key: string) => String(data.get(key) ?? "").trim();
        const draft: Definition = {
          definition: field("definition"),
          category: field("category"),
          full_name: field("full_name"),
          aliases: list(field("aliases")),
          translations: list(field("translations")),
          related: list(field("related")),
          reference: field("reference"),
        };
        if (!entry) {
          save({
            kind: "create",
            terms: [
              {
                term: field("term"),
                scope: field("scope") === "global" ? "global" : "project",
                draft,
              },
            ],
          });
          return;
        }
        const action =
          (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ??
          "edit";
        save({
          kind: "decision",
          id: entry.id,
          revision: entry.revision,
          draft,
          action:
            action === "approve" && approve
              ? "approve"
              : action === "reject"
                ? "reject"
                : action === "retire"
                  ? "retire"
                  : "edit",
        });
      }}
    >
      <div className="row between">
        <h2>{entry ? entry.term : tr("ui.newTerm")}</h2>
        <button type="button" onClick={cancel} disabled={busy}>
          {tr("ui.close")}
        </button>
      </div>
      {entry ? (
        <small>
          {entry.scope === "global" ? "Global" : project} {tr("ui.revision")}{" "}
          {entry.revision}
        </small>
      ) : (
        <div className="scenario-fields">
          <label>
            {tr("ui.termOrAcronym")}
            <input name="term" required minLength={2} maxLength={120} />
          </label>
          <label>
            {tr("ui.scope")}
            <select name="scope">
              <option value="project">{project}</option>
              <option value="global">Global</option>
            </select>
          </label>
        </div>
      )}
      {entry?.published && (
        <details open>
          <summary>{tr("ui.currentVersion")}</summary>
          <p>{entry.published.full_name}</p>
          <p>{entry.published.definition}</p>
          <p>
            {[...entry.published.aliases, ...entry.published.translations].join(
              " · ",
            )}
          </p>
        </details>
      )}
      {entry?.confidence && (
        <p className="notice">
          {tr("ui.aiConfidence")} {confidence[entry.confidence]}
          <br />
          {entry.uncertainty}
        </p>
      )}
      {entry && entry.evidence.length > 0 && (
        <details>
          <summary>
            {tr("ui.sourcesAndExamples")}
            {entry.evidence.length})
          </summary>
          {entry.evidence.map((e) => (
            <section key={e.source}>
              <strong>{e.source}</strong>
              <blockquote>{e.excerpt}</blockquote>
            </section>
          ))}
        </details>
      )}
      <fieldset
        className="stack"
        disabled={busy}
        onChange={() => setApprove(false)}
      >
        <div className="scenario-fields">
          <label>
            {tr("ui.fullName")}
            <input
              name="full_name"
              defaultValue={initial?.full_name}
              maxLength={250}
            />
          </label>
          <label>
            {tr("ui.category")}
            <input
              name="category"
              defaultValue={initial?.category}
              maxLength={100}
            />
          </label>
        </div>
        <label>
          {tr("ui.definition")}
          <textarea
            name="definition"
            defaultValue={initial?.definition}
            rows={4}
            maxLength={1500}
            required={approve}
          />
        </label>
        <small>
          {tr("ui.separateEntriesWithSemicolonsOnlyEquivalentSynonyms")}
        </small>
        {(
          [
            ["aliases", tr("ui.synonyms")],
            ["translations", tr("ui.translations")],
            ["related", tr("ui.relatedTerms")],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            {label}
            <input name={key} defaultValue={initial?.[key].join("; ")} />
          </label>
        ))}
        <label>
          {tr("ui.validationReference")}
          <input
            name="reference"
            defaultValue={initial?.reference}
            maxLength={500}
          />
        </label>
      </fieldset>
      {approve && (
        <p className="notice">
          {tr("ui.confirmYouReviewedTheSourcesAndDefinition")}{" "}
          {entry?.scope === "global"
            ? tr("ui.acrossAllProjectsInThisOrganization")
            : tr("ui.inThisProject")}
          .
        </p>
      )}
      <div className="row">
        <button type="submit" value="edit" disabled={busy}>
          {tr("ui.saveProposal")}
        </button>
        {entry && (
          <>
            {approve ? (
              <button
                className="primary"
                type="submit"
                value="approve"
                disabled={busy}
              >
                {tr("ui.confirmPublication")}
              </button>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={(e) => {
                  e.preventDefault();
                  setApprove(true);
                }}
              >
                {tr("ui.approve")}
              </button>
            )}
            {["proposed", "review", "discovered"].includes(entry.status) && (
              <button
                type="submit"
                value="reject"
                disabled={busy}
                formNoValidate
              >
                {tr("ui.rejectProposal")}
              </button>
            )}
            {entry.published && (
              <button
                type="submit"
                value="retire"
                formNoValidate
                disabled={busy}
                onClick={(e) => {
                  if (!confirm(tr("ui.removeThisTermFromFutureAnalyses")))
                    e.preventDefault();
                }}
              >
                {tr("ui.markObsolete")}
              </button>
            )}
            {entry.scope === "project" &&
              !["obsolete", "rejected"].includes(entry.status) && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    if (
                      confirm(tr("ui.reviewSourcesAgainTheApprovedVersionWill"))
                    )
                      save({ kind: "discover", term: entry.term });
                  }}
                >
                  {tr("ui.reanalyzeSources")}
                </button>
              )}
          </>
        )}
      </div>
    </form>
  );
}
