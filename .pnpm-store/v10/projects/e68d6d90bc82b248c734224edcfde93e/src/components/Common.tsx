import { t as tr } from "../i18n";
import { ArrowUpRight, ChevronLeft, ChevronRight, Inbox } from "lucide-react";
import type { ReactNode } from "react";
import { number } from "../utils";
export function Score({ score }: { score: number }) {
  return (
    <span
      className={
        "score " + (score >= 8 ? "green" : score >= 6 ? "amber" : "red")
      }
    >
      {number(score)}
    </span>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox size={24} />
      {children}
    </div>
  );
}
export function External({
  href,
  children,
}: {
  href?: string;
  children: ReactNode;
}) {
  return href && /^https?:\/\//i.test(href) ? (
    <a
      className="external"
      target="_blank"
      rel="noopener noreferrer"
      href={href}
    >
      {children} <ArrowUpRight size={15} />
    </a>
  ) : (
    <span>{children}</span>
  );
}
export function Pager({
  page,
  more,
  onChange,
}: {
  page: number;
  more: boolean;
  onChange: (i: number) => void;
}) {
  return (
    <footer className="row end">
      <button
        aria-label={tr("ui.previous")}
        disabled={!page}
        onClick={() => onChange(page - 1)}
      >
        <ChevronLeft />
      </button>
      {tr("ui.page")} {page + 1}
      <button
        aria-label={tr("ui.next")}
        disabled={!more}
        onClick={() => onChange(page + 1)}
      >
        <ChevronRight />
      </button>
    </footer>
  );
}
export function Download({ value, name }: { value: unknown; name: string }) {
  return (
    <a
      className="button"
      download={name + ".json"}
      href={
        "data:application/json;charset=utf-8," +
        encodeURIComponent(JSON.stringify(value, null, 2))
      }
    >
      {tr("ui.exportJSON")}
    </a>
  );
}
