import { t as tr } from "../../i18n";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { filterOptions } from "../../services/batches";

type ChoiceProps = {
  title: string;
  values: string[];
  selected: string[];
  change: (values: string[]) => void;
};
function Choices({ title, values, selected, change }: ChoiceProps) {
  const [term, setTerm] = useState("");
  const shown = values.filter((v) =>
    v.toLowerCase().includes(term.trim().toLowerCase()),
  );
  return (
    <details className="batch-choices">
      <summary>
        {title} · {selected.join(", ") || tr("ui.noFilter")}
      </summary>
      <input
        aria-label={tr("ui.filter") + " " + title}
        placeholder={tr("ui.searchOrEnterAValue")}
        value={term}
        onChange={(e) => setTerm(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.preventDefault();
        }}
      />
      <div className="batch-list stack">
        {Array.from(new Set([...selected, ...shown])).map((v) => (
          <label key={v} className="kb-check">
            <input
              type="checkbox"
              checked={selected.includes(v)}
              onChange={(e) =>
                change(
                  e.target.checked
                    ? [...selected, v]
                    : selected.filter((s) => s !== v),
                )
              }
            />
            {v}
          </label>
        ))}
        {!shown.length && !term && <small>{tr("ui.enterAValueToAdd")}</small>}
      </div>
      {term.trim() && !values.includes(term.trim()) && (
        <button
          type="button"
          onClick={() => {
            change([
              ...new Set([
                ...selected,
                ...term
                  .split(",")
                  .map((v) => v.trim())
                  .filter(Boolean),
              ]),
            ]);
            setTerm("");
          }}
        >
          {tr("ui.addValue")}
        </button>
      )}
      {!!selected.length && (
        <button type="button" onClick={() => change([])}>
          {tr("ui.clear")} {title.toLowerCase()}
        </button>
      )}
    </details>
  );
}

export function SearchFilters({
  busy,
  searching,
  reset,
  submit,
}: {
  busy: boolean;
  searching: boolean;
  reset: () => void;
  submit: (data: Record<string, unknown>) => void;
}) {
  const { data, isPending, isError } = useQuery({
    queryKey: ["batch-options"],
    queryFn: ({ signal }) => filterOptions(signal),
    staleTime: 300000,
    retry: false,
  });
  const [types, setTypes] = useState(["Bug"]);
  const [states, setStates] = useState<string[]>([]);
  const [severity, setSeverity] = useState<string[]>([]);
  const [error, setError] = useState("");
  const names = Object.keys(data?.types ?? {}).sort();
  const statesFor = (selected: string[]) =>
    Array.from(
      new Set(
        (selected.length ? selected : names).flatMap(
          (t) => data?.types[t] ?? [],
        ),
      ),
    );
  const clear = () => {
    reset();
    setError("");
  };
  return (
    <form
      className="stack"
      onChange={clear}
      onReset={() => {
        clear();
        setTypes([]);
        setStates([]);
        setSeverity([]);
      }}
      onSubmit={(e) => {
        e.preventDefault();
        const data: Record<string, unknown> = {};
        for (const [key, values] of Object.entries({
          types,
          states,
          severity,
        })) {
          const value = values.join(",");
          if (value.length > 255) {
            setError(tr("ui.limitTypesStatesOrSeveritySelectionsTo"));
            return;
          }
          if (value) data[key] = value;
        }
        const fields = new FormData(e.currentTarget);
        const raw = String(fields.get("ids") ?? "").trim();
        if (raw) {
          const tokens = raw.split(/[,;\s]+/).filter(Boolean);
          const ids = Array.from(new Set(tokens.map(Number)));
          if (
            !ids.length ||
            ids.length > 500 ||
            tokens.some(
              (v) =>
                !/^\d+$/.test(v) || Number(v) < 1 || Number(v) > 2147483647,
            )
          ) {
            setError(tr("ui.enterUpTo500PositiveNumericIDs"));
            return;
          }
          data.ids = ids;
        }
        fields.forEach((v, k) => {
          const value = String(v).trim();
          if (k !== "ids" && value)
            data[k] = k.endsWith("_days") ? Number(value) : value;
        });
        setError("");
        submit(data);
      }}
    >
      <fieldset disabled={busy} className="stack batch-fields">
        <legend>{tr("ui.classification")}</legend>
        {isPending ? (
          <small role="status">{tr("ui.loadingAzureDevOpsOptions")}</small>
        ) : isError ||
          !names.length ||
          !data?.areas.length ||
          !data.iterations.length ? (
          <small role="status">
            {tr("ui.someSuggestionsAreUnavailableYouCanEnter")}
          </small>
        ) : null}
        <div className="batch-grid">
          <Choices
            title={tr("ui.types")}
            values={names}
            selected={types}
            change={(next) => {
              clear();
              setTypes(next);
              const available = statesFor(next);
              if (available.length)
                setStates(states.filter((v) => available.includes(v)));
            }}
          />
          <Choices
            title={tr("ui.states")}
            values={statesFor(types)}
            selected={states}
            change={(v) => {
              clear();
              setStates(v);
            }}
          />
          <Choices
            title={tr("ui.severities")}
            values={data?.severities ?? []}
            selected={severity}
            change={(v) => {
              clear();
              setSeverity(v);
            }}
          />
        </div>
        <div className="kb-grid">
          <label>
            {tr("ui.area")}
            <input
              name="area"
              list="areas"
              placeholder={tr("ui.searchAreaPath")}
              maxLength={255}
            />
          </label>
          <datalist id="areas">
            {data?.areas.map((v) => (
              <option key={v} value={v} />
            ))}
          </datalist>
          <label>
            {tr("ui.iteration")}
            <input
              name="iteration"
              list="iterations"
              placeholder={tr("ui.searchSprintOrIteration")}
              maxLength={255}
            />
          </label>
          <datalist id="iterations">
            {data?.iterations.map((v) => (
              <option key={v} value={v} />
            ))}
          </datalist>
          <label>
            {tr("ui.assignedTo")}
            <input
              name="assigned_to"
              placeholder={tr("ui.nameOrEmail")}
              maxLength={255}
            />
          </label>
          <label>
            Tag
            <input name="tag" placeholder={tr("ui.tagName")} maxLength={255} />
          </label>
        </div>
      </fieldset>
      <fieldset disabled={busy} className="stack batch-fields">
        <legend>{tr("ui.periodAndTickets")}</legend>
        <div className="kb-grid">
          {["created_days", "changed_days"].map((key, i) => (
            <label key={key}>
              {i
                ? tr("ui.changedInTheLastDays")
                : tr("ui.createdInTheLastDays")}
              <input
                type="number"
                min={1}
                max={36500}
                list="days"
                name={key}
                placeholder={tr("ui.noLimit")}
              />
            </label>
          ))}
          <datalist id="days">
            {[7, 15, 30, 60, 90, 180].map((n) => (
              <option value={n} key={n} />
            ))}
          </datalist>
        </div>
        <label>
          {tr("ui.specificIDs")}
          <textarea
            rows={2}
            name="ids"
            placeholder={tr("ui.pasteUpTo500IDsSeparatedBy")}
          />
        </label>
        <small>{tr("ui.otherFiltersAlsoApplyToIDsClear")}</small>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      <div className="row">
        <button className="primary" disabled={busy}>
          {searching ? tr("ui.searching") : tr("ui.findTickets")}
        </button>
        <button type="reset" disabled={busy}>
          {tr("ui.clearFilters")}
        </button>
      </div>
    </form>
  );
}
