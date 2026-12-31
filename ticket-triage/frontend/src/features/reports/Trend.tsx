import { t as tr, display } from "../../i18n";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DataRow } from "../../services/reports";
import { label } from "./ReportTable";

export function Trend({
  rows,
  production,
}: {
  rows: DataRow[];
  production: boolean;
}) {
  const [metric, setMetric] = useState(
    production ? "declared" : "requirements",
  );
  const options = production
    ? ["declared", "adjusted", "potential", "confirmed", "rate"]
    : ["requirements", "tests", "score", "count"];
  const [scope, setScope] = useState("Consolidado");
  const modes = [...new Set(rows.map((row) => String(row.mode)))];
  const data = production ? rows.filter((row) => row.mode === scope) : rows;
  if (!rows.length) return null;
  return (
    <section className="stack">
      <div className="batch-grid">
        <label>
          {tr("ui.chartMetric")}
          <select value={metric} onChange={(e) => setMetric(e.target.value)}>
            {options.map((k) => (
              <option key={k} value={k}>
                {label(k)}
              </option>
            ))}
          </select>
        </label>
        {production && (
          <label>
            {tr("ui.seriesByMode")}
            <select value={scope} onChange={(e) => setScope(e.target.value)}>
              {modes.map((m) => (
                <option key={m} value={m}>
                  {display(m)}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <div
        style={{ height: 230, minWidth: 0 }}
        aria-label={label(metric) + " " + tr("ui.byPeriod")}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis dataKey="period" stroke="var(--muted)" fontSize={12} />
            <YAxis
              width={40}
              stroke="var(--muted)"
              fontSize={12}
              domain={[
                0,
                ["rate", "requirements", "tests"].includes(metric)
                  ? 100
                  : metric === "score"
                    ? 10
                    : "auto",
              ]}
            />
            <Tooltip
              contentStyle={{
                background: "var(--surface)",
                color: "var(--ink)",
              }}
              cursor={{ fill: "var(--soft)" }}
            />
            <Bar
              name={label(metric)}
              dataKey={metric}
              fill="var(--accent)"
              maxBarSize={62}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
