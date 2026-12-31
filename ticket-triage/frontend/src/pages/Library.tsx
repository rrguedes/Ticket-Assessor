import { t as tr } from "../i18n";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { evidence } from "../services/api";
import { Empty, Pager } from "../components/Common";
export function Library({ kind, title }: { kind: string; title: string }) {
  const [q, set] = useState(""),
    [page, setPage] = useState(0);
  const { data, error } = useQuery({
    queryKey: ["evidence", kind, q, page],
    queryFn: () => evidence(kind, q, page),
  });
  return (
    <div className="stack">
      <div>
        <h1>{title}</h1>
        <p className="muted">
          {kind === "defects"
            ? tr("ui.defectsInTheLocalCache")
            : tr("ui.referencesConsultedInSavedEvaluations")}
        </p>
      </div>
      <label className="search">
        <Search />
        <input
          aria-label={tr("ui.search")}
          type="search"
          placeholder={
            kind === "defects"
              ? tr("ui.searchByIDOrTitle")
              : tr("ui.searchReferences")
          }
          value={q}
          onChange={(e) => {
            set(e.target.value);
            setPage(0);
          }}
        />
      </label>
      <section className="panel padded">
        {data?.length ? (
          data.slice(0, 20).map((v, i) => (
            <details key={q + page + ":" + i}>
              <summary>{v.title}</summary>
              <p>{v.content}</p>
            </details>
          ))
        ) : (
          <Empty>
            {error?.message ||
              (data ? tr("ui.noRecordsFound") : tr("ui.loading"))}
          </Empty>
        )}
        <Pager page={page} more={(data?.length || 0) > 20} onChange={setPage} />
      </section>
    </div>
  );
}
