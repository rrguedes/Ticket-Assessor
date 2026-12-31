import { t as tr, locale } from "./i18n";
import type { Artifact, Comparison, Row } from "./types";

export function artifactLabel(artifact?: Artifact | null) {
  if (!artifact) return tr("ui.artifactUnknown");
  const language =
    artifact.language === "en-US"
      ? tr("ui.artifactEnglish")
      : tr("ui.artifactPortuguese");
  return `${language} · ${tr("ui.artifactVersion")} ${artifact.version}`;
}

export const date = (s?: string) =>
  s && Number.isFinite(Date.parse(s))
    ? new Date(s).toLocaleString(locale(), {
        dateStyle: "short",
        timeStyle: "short",
      })
    : tr("ui.notProvided");
export const number = (n: number) =>
  n.toLocaleString(locale(), {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
export function parseAnalysis(raw?: string): {
  analysis: Comparison[];
  conclusion: string;
} {
  try {
    const parsed = JSON.parse(
      (raw || "").trim().replace(/^```(?:json)?|```$/gi, ""),
    );
    if (
      Array.isArray(parsed?.analysis) &&
      parsed.analysis.every(
        (c: Comparison) =>
          c &&
          typeof c.defect_id === "number" &&
          ["Alta", "Média", "Baixa"].includes(c.similarity) &&
          typeof c.justification === "string" &&
          typeof c.differences === "string",
      )
    ) {
      return {
        analysis: parsed.analysis,
        conclusion:
          typeof parsed.conclusion === "string" ? parsed.conclusion : "",
      };
    }
    const flatten = (v: unknown): string =>
      Array.isArray(v)
        ? v.map(flatten).join("\n")
        : v && typeof v === "object"
          ? Object.entries(v)
              .map(([k, x]) => k.replaceAll("_", " ") + ": " + flatten(x))
              .join("\n")
          : String(v ?? "");
    return { analysis: [], conclusion: flatten(parsed) };
  } catch {
    return { analysis: [], conclusion: raw || "" };
  }
}
export function filterRows(
  rows: Row[],
  query: string,
  days: number,
  band: string,
  sort: string,
) {
  return rows
    .filter(
      (r) =>
        (r.ticket_id + " " + (r.ticket_title || ""))
          .toLowerCase()
          .includes(query.trim().replace(/^#/, "").toLowerCase()) &&
        (!days || Date.parse(r.evaluated_at) >= Date.now() - days * 86400000) &&
        (!band ||
          (band === "low"
            ? r.score < 6
            : band === "mid"
              ? r.score >= 6 && r.score < 8
              : r.score >= 8)),
    )
    .sort((a, b) =>
      sort === "score"
        ? b.score - a.score
        : sort === "lowest"
          ? a.score - b.score
          : (sort === "old" ? 1 : -1) *
            (Date.parse(a.evaluated_at) - Date.parse(b.evaluated_at)),
    );
}
