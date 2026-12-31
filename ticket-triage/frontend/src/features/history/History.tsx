import { t as tr, locale, analysisLanguage } from "../../i18n";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ChevronRight,
  Clock3,
  RefreshCw,
  Search,
} from "lucide-react";
import { date, filterRows } from "../../utils";
import type { Row, Evaluation, Check } from "../../types";
import { versions } from "../../services/api";
import { Score, Pager, Empty, Download } from "../../components/Common";
import { Result } from "../evaluation/Result";
const checkLabels: Record<Check, string> = {
  get documents() {
    return tr("ui.operatingModes");
  },
  get requirements() {
    return tr("ui.requirementsCoverage");
  },
  get test_cases() {
    return tr("ui.testCases");
  },
  get existing_defects() {
    return tr("ui.similarDefects");
  },
  get additional_coverage() {
    return tr("ui.additionalCoverage");
  },
  get requirement_review() {
    return tr("ui.requirementsReview");
  },
};

function RecordedChecks({ row }: { row: Row }) {
  const checks = new Set(row.requested_checks);
  if (row.has_proposals) checks.add("additional_coverage");
  if (row.has_requirements) checks.add("requirement_review");
  return (
    <span className="record-checks" aria-label={tr("ui.additionalChecks")}>
      {[...checks].map((key) => (
        <span className="badge neutral" key={key}>
          {checkLabels[key]}
        </span>
      ))}
      {!checks.size && (
        <small>
          {row.requested_checks
            ? tr("ui.noAdditionalChecks")
            : tr("ui.checksNotRecorded")}
        </small>
      )}
    </span>
  );
}

export function Records({
  rows,
  recent = false,
}: {
  rows: Row[];
  recent?: boolean;
}) {
  return (
    <div className="records">
      {recent && (
        <div className="row between recent">
          <h2 className="row">
            <Clock3 />
            {tr("ui.recentEvaluations")}
          </h2>
          <Link to="/history">
            {tr("ui.viewHistory")} <ArrowRight />
          </Link>
        </div>
      )}
      {rows.length ? (
        <>
          <div className="record heads">
            <span>{tr("ui.ticketAndChecks")}</span>
            <span>{tr("ui.type")}</span>
            <span>{tr("ui.score")}</span>
            <span>{tr("ui.evaluatedOn")}</span>
          </div>
          {rows.map((r) => (
            <Link
              className="record"
              key={r.id}
              to={"/history/" + r.ticket_id + "/" + r.id}
            >
              <span className="record-info">
                <span className="ticket">
                  <b className="ticket-id">#{r.ticket_id}</b>
                  <span title={r.ticket_title || ""}>
                    {r.ticket_title || tr("ui.untitled")}
                  </span>
                </span>
                <RecordedChecks row={r} />
                <small>{analysisLanguage(r.analysis_language)}</small>
              </span>
              <span className="type">{r.ticket_type || "—"}</span>
              <Score score={r.score} />
              <time>{date(r.evaluated_at)}</time>
              <ChevronRight />
            </Link>
          ))}
        </>
      ) : (
        <Empty>{tr("ui.noEvaluationsFound")}</Empty>
      )}
    </div>
  );
}
export function History({
  rows,
  refresh,
}: {
  rows: Row[];
  refresh: () => void;
}) {
  const [q, setQuery] = useState(""),
    [days, setDays] = useState(0),
    [band, setBand] = useState(""),
    [sort, setSort] = useState("new"),
    [page, setPage] = useState(0);
  const filtered = filterRows(rows, q, days, band, sort);
  return (
    <div className="stack">
      <div className="row between">
        <h1>{tr("ui.history")}</h1>
        <Link to="/reports?history=1">{tr("ui.combineEvaluations")}</Link>
      </div>
      <div className="row filters" onChange={() => setPage(0)}>
        <label className="search">
          <Search />
          <input
            type="search"
            aria-label={tr("ui.searchByIDOrTitle")}
            placeholder={tr("ui.searchByIDOrTitle")}
            value={q}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select
          aria-label={tr("ui.period")}
          value={days}
          onChange={(e) => setDays(+e.target.value)}
        >
          <option value={0}>{tr("ui.allTime")}</option>
          {[7, 30, 90].map((n) => (
            <option key={n} value={n}>
              {tr("ui.last")} {n} {tr("ui.days")}
            </option>
          ))}
        </select>
        <select
          aria-label={tr("ui.score")}
          value={band}
          onChange={(e) => setBand(e.target.value)}
        >
          <option value="">{tr("ui.allScores")}</option>
          <option value="low">{tr("ui.below6")}</option>
          <option value="mid">{tr("ui.label6ToUnder8")}</option>
          <option value="high">{tr("ui.label8OrHigher")}</option>
        </select>
        <select
          aria-label={tr("ui.sort")}
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="new">{tr("ui.newestFirst")}</option>
          <option value="old">{tr("ui.oldestFirst")}</option>
          <option value="score">{tr("ui.highestScore")}</option>
          <option value="lowest">{tr("ui.lowestScore")}</option>
        </select>
        <button onClick={refresh} aria-label={tr("ui.refresh")}>
          <RefreshCw />
        </button>
      </div>
      <div className="row between">
        <small>
          {filtered.length} {tr("ui.evaluationsAlt")}
        </small>
        <Download value={filtered} name="historico" />
      </div>
      <section className="panel">
        <Records rows={filtered.slice(page * 12, page * 12 + 12)} />
        <Pager
          page={page}
          more={filtered.length > (page + 1) * 12}
          onChange={setPage}
        />
      </section>
    </div>
  );
}
export function Detail({
  base,
  repeat,
}: {
  base: string;
  repeat: (i: Evaluation) => void;
}) {
  const { ticket = "", id } = useParams();
  const { data, error } = useQuery({
    queryKey: ["versions", ticket],
    queryFn: () => versions(ticket),
  });
  const [other, setOther] = useState(0);
  const current = data?.find((i) => String(i.id) === id),
    compare = data?.find((i) => i.id === other);
  return (
    <div className="stack">
      <div className="row between">
        <Link to="/history">{tr("ui.historyAlt")}</Link>
        {data && data.length > 1 && (
          <select
            aria-label={tr("ui.compareEvaluations")}
            value={other}
            onChange={(e) => setOther(+e.target.value)}
          >
            <option value={0}>{tr("ui.compareWithAnotherEvaluation")}</option>
            {data
              .filter((i) => i !== current)
              .map((i) => (
                <option key={i.id} value={i.id}>
                  {date(i.evaluated_at)} · {tr("ui.score")}{" "}
                  {i.score.toLocaleString(locale())}
                </option>
              ))}
          </select>
        )}
      </div>
      {current ? (
        <div className={compare ? "comparison" : ""}>
          <Result historical item={current} base={base} repeat={repeat} />
          {compare && <Result historical item={compare} base={base} />}
        </div>
      ) : (
        <Empty>
          {error?.message ||
            (data ? tr("ui.recordNotFound") : tr("ui.loading"))}
        </Empty>
      )}
    </div>
  );
}
