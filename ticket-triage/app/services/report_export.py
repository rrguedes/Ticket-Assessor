import csv
import io
import json
from pathlib import Path

import xlsxwriter

from app.i18n import STATUS

LABELS = json.loads((Path(__file__).parents[1] / "report_labels.json").read_text(encoding="utf-8"))
LABELS.update({
    "section": ("Seção", "Section"), "methodology": ("Metodologia", "Methodology"),
    "item": ("Item", "Item"), "value": ("Valor", "Value"), "project": ("Projeto", "Project"),
    "filters": ("Filtros", "Filters"), "assigned_to": ("Responsável", "Assigned to"),
    "order": ("Ordem", "Order"), "empty": ("Sem registros", "No records"),
    "yes": ("Sim", "Yes"), "no": ("Não", "No"), "omission": ("Possível omissão", "Possible omission"),
    "verify": ("Revisar", "Review"), "no_signal": ("Sem indicação", "No indication"),
})
ENGLISH = {pt: en for pt, en in LABELS.values()} | STATUS | {
    "Consolidado": "All modes", "Sem análise": "Not analyzed", "Sem par": "No pair",
    "Vínculo ausente": "Missing link", "Indisponível": "Unavailable", "Pendente": "Pending",
    "Confirmado": "Confirmed", "Descartado": "Dismissed", "Não identificado": "Unidentified",
    "Inconclusiva": "Inconclusive", "Reutilizada": "Reused", "Processada": "Processed",
    "Parcialmente reutilizada": "Partially reused", "Indeterminada": "Unknown",
    "Sem alteração local detectada": "No local change detected", "Desatualizada": "Outdated",
    "Revisar requisito": "Review requirement", "Revisar teste": "Review test",
    "Conferir vínculo": "Check link", "Sem versão": "No release", "Sem data": "No date",
}


def cell(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return "" if value is None else value


def export_report(report, filters, kind, locale=None):
    en = locale == "en-US"

    def label(key):
        if en and key in ("Total", "Parcial", "Ausente", "Inconclusiva"):
            return ENGLISH[key]
        return LABELS[key][en] if locale and key in LABELS else key

    def present(key, value):
        if isinstance(value, bool):
            return label("yes" if value else "no")
        if isinstance(value, list) and key in ("audited", "deficiencies"):
            return cell([label(k) for k in value])
        if not isinstance(value, str):
            return cell(value)
        if key == "classification":
            return label({"missing": "omission", "review": "verify", "negative": "no_signal"}.get(value, value))
        if key in ("signal", "indicator", "origin", "confidence", "item"):
            return label(value)
        if en and key in ("requirements", "tests", "reviewed", "mode", "period", "trace", "action",
                          "execution", "review", "field", "priority", "validity", "error"):
            return " · ".join(ENGLISH.get(part, part) for part in value.split(" · "))
        return value

    tables = {**report["tables"], "methodology": [
        {"item": "project", "value": report["project"]},
        {"item": "filters", "value": filters.model_dump(mode="json")},
        {"item": "rate", "value": "Declared production defects / audited defects or full coverage / conclusive results (%)" if en else "Produção declarada / defeitos auditados ou cobertura total / conclusivos (%)"},
        {"item": "date", "value": "Creation for production and evaluation for quality, UTC." if en else "Criação para produção e avaliação para qualidade, UTC."},
        {"item": "formal_rate", "value": "Formal pairs / pairs with available links query (%)" if en else "Pares formais / pares com consulta disponível (%)"},
        {"item": "modes", "value": "Tickets can belong to multiple modes. Totals exclude duplicates." if en else "Um ticket pode pertencer a vários modos. Consolidado sem duplicatas."},
    ]}
    if kind == "csv":
        text = io.StringIO(newline="")
        writer = csv.writer(text, delimiter=";", quoting=csv.QUOTE_ALL)
        keys = list(dict.fromkeys(k for rows in tables.values() for row in rows for k in row))
        writer.writerow([label("section"), *map(label, keys)])
        for section, rows in tables.items():
            for row in rows:
                values = [present(k, row.get(k)) for k in keys]
                writer.writerow([label(section), *["'" + v if isinstance(v, str) and
                                v.lstrip().startswith(("=", "+", "-", "@")) else v for v in values]])
        return text.getvalue().encode("utf-8-sig")
    output = io.BytesIO()
    with xlsxwriter.Workbook(output, {"in_memory": True, "strings_to_formulas": False,
                                     "strings_to_urls": False}) as book:
        style = book.add_format({"bold": True, "font_color": "white", "bg_color": "#303044"})
        for name, rows in tables.items():
            sheet = book.add_worksheet(label(name)[:31])
            keys = list(dict.fromkeys(k for row in rows for k in row))
            sheet.freeze_panes(1, 1)
            sheet.write_row(0, 0, list(map(label, keys)) or [label("empty")], style)
            for i, key in enumerate(keys):
                sheet.set_column(i, i, 45 if key in ("title","behavior","reason","quote") else 19)
            for i, row in enumerate(rows, 1):
                sheet.write_row(i, 0, [present(k, row.get(k)) for k in keys])
            if keys:
                sheet.autofilter(0, 0, len(rows), len(keys)-1)
    return output.getvalue()
