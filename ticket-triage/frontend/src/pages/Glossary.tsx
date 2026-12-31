import { t as tr } from "../i18n";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { TermEditor } from "../features/glossary/TermEditor";
import { loadGlossary, changeGlossary, type Entry } from "../services/glossary";

const statuses: Record<Entry["status"], string> = {
  get discovered() {
    return tr("ui.discovered");
  },
  get proposed() {
    return tr("ui.proposed");
  },
  get approved() {
    return tr("ui.approved");
  },
  get review() {
    return tr("ui.underReview");
  },
  get rejected() {
    return tr("ui.rejected");
  },
  get obsolete() {
    return tr("ui.obsolete");
  },
};
const sources: Record<string, string> = {
  get test() {
    return tr("ui.tests");
  },
  get requirement() {
    return tr("ui.requirements");
  },
  pdf: "PDF",
  get defect() {
    return tr("ui.defects");
  },
};
export default function Glossary() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["glossary"],
    queryFn: ({ signal }) => loadGlossary(signal),
  });
  const [editing, edit] = useState<Entry | "new">();
  const [search, filter] = useState("");
  const [status, select] = useState("");
  const [notice, setNotice] = useState("");
  const mutation = useMutation({
    mutationFn: changeGlossary,
    onSuccess: (rows, request) => {
      setNotice(
        request.kind === "discover"
          ? rows.length
            ? rows.length + " " + tr("ui.proposalSToReview")
            : tr("ui.noNewOrUpdatedTermsInThe")
          : tr("ui.changesSaved"),
      );
      if (request.kind === "discover" && request.term && rows.length)
        edit(rows[0]);
      else edit(undefined);
    },
    onSettled: () => client.invalidateQueries({ queryKey: ["glossary"] }),
  });
  if (query.isPending) return <p role="status">{tr("ui.loadingGlossary")}</p>;
  if (query.isError)
    return (
      <button onClick={() => query.refetch()}>{tr("ui.reloadGlossary")}</button>
    );
  const { project, entries } = query.data;
  const busy = mutation.isPending;
  const visible = entries.filter(
    (e) =>
      (!status || status === e.status) &&
      [
        e.term,
        e.scope === "global" ? "Global" : project,
        JSON.stringify(e.draft),
        JSON.stringify(e.published),
      ]
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  function open(entry: Entry | "new" | undefined) {
    edit(entry);
    setNotice("");
    mutation.reset();
    window.scrollTo(0, 0);
  }
  return (
    <div className="stack scenario glossary">
      <h1>
        {tr("ui.glossaryAlt")} {project}
      </h1>
      <p>{tr("ui.analysesUseApprovedVersionsOnlyProjectVocabulary")}</p>
      <div className="row">
        <strong>
          {entries.length} {tr("ui.terms")}
        </strong>
        <span className="badge green">
          {tr("ui.published")} {entries.filter((e) => e.published).length}
        </span>
        <span className="badge neutral">
          {
            entries.filter((e) =>
              ["discovered", "proposed", "review"].includes(e.status),
            ).length
          }{" "}
          {tr("ui.toReview")}
        </span>
      </div>
      {!editing && (
        <div className="row">
          <button disabled={busy} onClick={() => open("new")}>
            {tr("ui.newTerm")}
          </button>
          <button
            disabled={busy}
            onClick={() => {
              setNotice("");
              mutation.mutate({ kind: "discover" });
            }}
          >
            {tr("ui.extractUpTo5TermsWithAI")}
          </button>
          <details>
            <summary>{tr("ui.importJSON")}</summary>
            <p>{tr("ui.listOfUpTo200ProposalsImporting")}</p>
            <input
              type="file"
              accept=".json"
              aria-label={tr("ui.termsFile")}
              disabled={busy}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                try {
                  if (file.size > 2000000) throw Error();
                  const terms = JSON.parse(await file.text());
                  if (!Array.isArray(terms)) throw Error();
                  mutation.mutate({ kind: "create", terms });
                } catch {
                  setNotice(tr("ui.checkTheJSONFormatAndThe2"));
                }
              }}
            />
          </details>
        </div>
      )}
      {busy ? (
        <p role="status">{tr("ui.processingGlossary")}</p>
      ) : mutation.isError ? (
        <p role="alert">{mutation.error.message}</p>
      ) : (
        notice && <p role="status">{notice}</p>
      )}
      {editing ? (
        <TermEditor
          key={editing === "new" ? "new" : editing.revision}
          project={project}
          busy={busy}
          entry={editing === "new" ? undefined : editing}
          cancel={() => open(undefined)}
          save={(change) => mutation.mutate(change)}
        />
      ) : (
        <>
          <div className="scenario-fields">
            <input
              className="search"
              placeholder={tr("ui.searchForAnAcronymDefinitionOrCategory")}
              aria-label={tr("ui.searchGlossary")}
              value={search}
              onChange={(e) => filter(e.target.value)}
            />
            <select
              aria-label={tr("ui.filterByState")}
              value={status}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">{tr("ui.allStates")}</option>
              {Object.entries(statuses).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {!visible.length && (
            <p>
              {entries.length
                ? tr("ui.noTermsMatchTheFilters")
                : tr("ui.addTheFirstTermOrExtractProposals")}
            </p>
          )}
          {visible.map((e) => (
            <article key={e.id} className="stack evidence">
              <div className="row between">
                <h3>
                  {e.term} {e.draft.full_name && "· " + e.draft.full_name}
                </h3>
                <span
                  className={
                    "badge " + (e.status === "approved" ? "green" : "neutral")
                  }
                >
                  {statuses[e.status]}
                </span>
              </div>
              <small>
                {e.scope === "global" ? "Global" : project} ·{" "}
                {e.draft.category || tr("ui.uncategorized")}
              </small>
              <p>
                {e.draft.definition || tr("ui.definitionNeedsClarification")}
              </p>
              <div className="row between">
                <small>
                  {Object.entries(e.counts)
                    .map(([k, n]) => sources[k] + " " + n)
                    .join(" · ")}
                </small>
                <button
                  disabled={busy}
                  aria-label={tr("ui.review") + " " + e.term}
                  onClick={() => open(e)}
                >
                  {tr("ui.reviewTerm")}
                </button>
              </div>
            </article>
          ))}
        </>
      )}
    </div>
  );
}
