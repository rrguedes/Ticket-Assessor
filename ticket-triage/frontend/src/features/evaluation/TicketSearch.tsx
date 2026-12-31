import { t as tr } from "../../i18n";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import type { TicketSuggestion } from "../../types";
import { suggestions } from "../../services/api";
import { ticketIndex, matches } from "./suggestions";

export function TicketSearch({
  value,
  onChange,
  rows,
}: {
  value: string;
  onChange: (id: string) => void;
  rows: TicketSuggestion[];
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("");
  const { data, isFetching, error } = useQuery({
    queryKey: ["ticket-suggestions"],
    queryFn: suggestions,
    enabled: open,
    staleTime: 300000,
  });
  const index = useMemo(() => ticketIndex(rows, data ?? []), [rows, data]);
  const options = matches(index, value);
  const current = options.findIndex((item) => item.ticket_id === active);
  const numeric = /^\d{1,12}$/.test(value);
  function close() {
    setOpen(false);
    setActive("");
  }
  function select(id: string) {
    onChange(id);
    close();
  }
  function move(direction: number) {
    setOpen(true);
    if (!options.length) return;
    const next =
      current < 0
        ? direction === 1
          ? 0
          : options.length - 1
        : (current + direction + options.length) % options.length;
    setActive(options[next].ticket_id);
    requestAnimationFrame(() =>
      document
        .getElementById("suggestion-" + options[next].ticket_id)
        ?.scrollIntoView({ block: "nearest" }),
    );
  }
  return (
    <div className="ticket-search">
      <div className="search">
        <Search aria-hidden />
        <input
          id="ticket"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls={open ? "ticket-options" : undefined}
          aria-activedescendant={
            open && current >= 0 ? "suggestion-" + active : undefined
          }
          autoComplete="off"
          required
          pattern="[0-9]{1,12}"
          title={tr("ui.selectASuggestionOrEnterANumeric")}
          placeholder={tr("ui.enterTheTicketNumberOrTitle")}
          value={value}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onBlur={close}
          onChange={(e) => {
            onChange(e.target.value.replace(/^#/, ""));
            setActive("");
            setOpen(true);
          }}
          onKeyDown={(e) => {
            if (e.nativeEvent.isComposing) return;
            if (e.key === "Escape" && open) {
              e.preventDefault();
              close();
            }
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              move(e.key === "ArrowDown" ? 1 : -1);
            }
            if (e.key === "Enter") {
              if (
                open &&
                (current >= 0 || (!numeric && value.trim() && options.length))
              ) {
                e.preventDefault();
                select(options[Math.max(0, current)].ticket_id);
              } else if (numeric) close();
            }
          }}
        />
      </div>
      {open && (
        <div className="suggestion-popup">
          <ul
            id="ticket-options"
            role="listbox"
            aria-label={tr("ui.suggestedTickets")}
          >
            {options.map((t) => (
              <li
                role="option"
                key={t.ticket_id}
                id={"suggestion-" + t.ticket_id}
                aria-selected={active === t.ticket_id}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => select(t.ticket_id)}
              >
                <span className="ticket-id">#{t.ticket_id}</span>
                <span>{t.ticket_title || tr("ui.untitled")}</span>
              </li>
            ))}
          </ul>
          {!options.length && (
            <p role="status">
              {isFetching
                ? tr("ui.searchingTickets")
                : error
                  ? tr("ui.cacheUnavailableEnterTheTicketNumber")
                  : numeric
                    ? tr("ui.outsideTheListYouCanEvaluateThis")
                    : tr("ui.noTicketsFoundTryADifferentTitle")}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
