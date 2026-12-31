import { useTranslation } from "react-i18next";
import { changeLanguage } from "./i18n";
import { t as tr, locale, display } from "./i18n";
import { lazy, Suspense, useEffect, useState } from "react";
import {
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  BookOpen,
  BookText,
  Database,
  Bug,
  ClipboardCheck,
  History as HistoryIcon,
  ChartColumn,
  ListChecks,
  LayoutDashboard,
  Menu,
  Moon,
  PanelLeft,
  ScanLine,
  Settings,
  Sun,
  X,
  ArrowUpRight,
} from "lucide-react";
import { useEvaluation } from "./features/evaluation/useEvaluation";
import { checksFor } from "./features/evaluation/Result";
import { Detail, History } from "./features/history/History";
import { Evaluate, Options } from "./pages/Evaluate";
import { Library } from "./pages/Library";
import { overview } from "./services/api";
import type { Check, Evaluation } from "./types";
const Reports = lazy(() => import("./pages/Reports"));
const Batches = lazy(() => import("./pages/Batches"));
const Knowledge = lazy(() => import("./pages/Knowledge"));
const Glossary = lazy(() => import("./pages/Glossary"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const main = [
  ["/", "Avaliar ticket", ScanLine],
  ["/batches", "Análise em lote", ListChecks],
  ["/dashboard", "Visão geral", LayoutDashboard],
  ["/reports", "Relatórios", ChartColumn],
  ["/history", "Histórico", HistoryIcon],
] as const;
const sources = [
  ["/knowledge", "Base de conhecimento", Database],
  ["/glossary", "Glossário", BookText],
  ["/defects", "Defeitos", Bug],
  ["/tests", "Casos de teste", ClipboardCheck],
  ["/requirements", "Documentos de modos de operação", BookOpen],
] as const;
const settings = ["/settings", "Configurações", Settings] as const;
function usePreference<T>(key: string, initial: T) {
  const [v, set] = useState<T>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) ?? "null") ?? initial;
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    localStorage.setItem(key, JSON.stringify(v));
  }, [v, key]);
  return [v, set] as const;
}
export default function App() {
  useTranslation();
  const [dark, setDark] = usePreference("ta.theme", false),
    [compact, setCompact] = usePreference("ta.compact", false),
    [defaults, setDefaults] = usePreference<Check[]>("ta.defaults", []);
  const [mobile, setMobile] = useState(false),
    [id, setId] = useState(""),
    [checks, setChecks] = useState(defaults);
  const location = useLocation(),
    navigate = useNavigate();
  const task = useEvaluation();
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ["overview"],
    queryFn: overview,
  });
  const rows = data?.items ?? [],
    base = data?.ticket_base ?? "";
  useEffect(() => {
    window.scrollTo(0, 0);
    setMobile(false);
  }, [location]);
  function repeat(i: Evaluation) {
    if (!task.started) {
      setId(i.ticket_id);
      setChecks(checksFor(i));
      task.run(i.ticket_id, checksFor(i));
    }
    navigate("/");
  }
  const renderLink = ([path, label, Icon]:
    (typeof main)[number] | (typeof sources)[number] | typeof settings) => (
    <NavLink
      key={path}
      title={display(label)}
      aria-label={display(label)}
      to={path}
      onClick={() => setMobile(false)}
    >
      <Icon />
      <span>{display(label)}</span>
    </NavLink>
  );
  return (
    <div
      className={
        "shell " +
        (dark ? "dark " : "") +
        (compact ? "compact " : "") +
        (mobile ? "opened" : "")
      }
      onKeyDown={(e) => {
        if (e.key === "Escape") setMobile(false);
      }}
    >
      {mobile && (
        <button
          className="shade"
          onClick={() => setMobile(false)}
          aria-label={tr("ui.closeMenu")}
        />
      )}
      <aside>
        <Link to="/" className="brand" aria-label="Wabtec - Ticket Assessor">
          <img
            className="wordmark"
            src="/static/css/wabtec-white.svg"
            alt="Wabtec"
          />
          <img className="brandIcon" src="/static/css/wabtec.ico" alt="" />
        </Link>
        <nav>
          <small>TCOS QA</small>
          {main.map(renderLink)}
          <small>{tr("ui.knowledgeBase")}</small>
          {sources.map(renderLink)}
        </nav>
        <div className="bottom">
          {renderLink(settings)}
          <div className="project">
            <i>{data?.project.slice(0, 2).toUpperCase() || "AZ"}</i>
            <span>
              <strong>{data?.project || tr("ui.project")}</strong>
              <small>Azure DevOps</small>
            </span>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <div className="row">
            <button
              className="icon desktop"
              aria-label={tr("ui.toggleSidebar")}
              onClick={() => setCompact(!compact)}
            >
              <PanelLeft />
            </button>
            <button
              className="icon mobile"
              aria-label={tr("ui.openMenu")}
              onClick={() => setMobile(!mobile)}
            >
              {mobile ? <X /> : <Menu />}
            </button>
            <span className="crumb">Workspace　 /　</span>
            <strong>
              {display(
                [...main, ...sources, settings].find(
                  ([p]) =>
                    location.pathname == p ||
                    location.pathname.startsWith(p + "/"),
                )?.[1] ?? "",
              )}
            </strong>
          </div>
          <div className="row">
            <button
              className="icon"
              aria-label={tr("ui.toggleTheme")}
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            {task.started && location.pathname !== "/" ? (
              <Link to="/">
                {tr("ui.analyzing")}
                {id}
              </Link>
            ) : (
              <small className="status">
                <span className="connection">
                  <i className={error ? "bad" : data ? "ok" : ""} />
                  {error
                    ? tr("ui.apiUnavailable")
                    : data
                      ? tr("ui.apiConnected")
                      : tr("ui.connecting")}
                </span>
                {!error && data?.model_name && (
                  <span className="model-name" title={data.model_name}>
                    <span>{tr("ui.model")} </span>
                    {data.model_name}
                  </span>
                )}
              </small>
            )}
            <select
              id="language"
              aria-label={tr("ui.language")}
              value={locale()}
              onChange={(e) => changeLanguage(e.target.value)}
            >
              <option value="pt-BR">PT</option>
              <option value="en-US">EN</option>
            </select>
          </div>
        </header>
        <main>
          {error && (
            <div className="notice" role="alert">
              {error.message}{" "}
              <button onClick={() => refetch()}>{tr("ui.tryAgain")}</button>
            </div>
          )}
          {!data && isFetching && (
            <div role="status">{tr("ui.loadingData")}</div>
          )}
          <Routes>
            <Route
              path="/"
              element={
                <Evaluate
                  {...{
                    task,
                    id,
                    setId,
                    checks,
                    setChecks,
                    rows,
                    base,
                    repeat,
                  }}
                />
              }
            />
            <Route
              path="/dashboard"
              element={
                <Suspense fallback={tr("ui.loading")}>
                  <Dashboard rows={rows} />
                </Suspense>
              }
            />
            <Route
              path="/history"
              element={<History rows={rows} refresh={refetch} />}
            />
            <Route
              path="/history/:ticket/:id"
              element={
                <Detail key={location.pathname} base={base} repeat={repeat} />
              }
            />
            <Route
              path="/batches"
              element={
                <Suspense fallback={tr("ui.loading")}>
                  <Batches />
                </Suspense>
              }
            />
            <Route
              path="/reports"
              element={
                <Suspense fallback={tr("ui.loading")}>
                  <Reports />
                </Suspense>
              }
            />
            {sources.map(([path, title]) => (
              <Route
                key={path}
                path={path}
                element={
                  path === "/knowledge" ? (
                    <Suspense fallback={<p>{tr("ui.loadingIndexes")}</p>}>
                      <Knowledge />
                    </Suspense>
                  ) : path === "/glossary" ? (
                    <Suspense fallback={<p>{tr("ui.loadingGlossary")}</p>}>
                      <Glossary />
                    </Suspense>
                  ) : (
                    <Library
                      key={path}
                      kind={path.slice(1)}
                      title={display(title)}
                    />
                  )
                }
              />
            ))}
            <Route
              path="/settings"
              element={
                <div className="stack">
                  <h1>{tr("ui.settings")}</h1>
                  <section className="panel padded stack">
                    <h2>{tr("ui.defaultChecks")}</h2>
                    <p>{tr("ui.preferencesSavedInThisBrowserForNew")}</p>
                    <Options
                      value={defaults}
                      change={(v) => {
                        setDefaults(v);
                        if (!task.started) setChecks(v);
                      }}
                    />
                    <div className="row between">
                      <button onClick={() => setDark(!dark)}>
                        {dark ? tr("ui.useLightTheme") : tr("ui.useDarkTheme")}
                      </button>
                      <a href="/legacy">
                        {tr("ui.legacyInterface")} <ArrowUpRight />
                      </a>
                    </div>
                  </section>
                </div>
              }
            />
            <Route
              path="*"
              element={<Link to="/">{tr("ui.backToEvaluation")}</Link>}
            />
          </Routes>
        </main>
      </div>
    </div>
  );
}
