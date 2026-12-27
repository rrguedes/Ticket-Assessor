import csv
import io
import json

import xlsxwriter


def cell(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return "" if value is None else value


def export_report(report, filters, kind):
    tables = {**report["tables"], "methodology": [
        {"item": "project", "value": report["project"]},
        {"item": "filters", "value": filters.model_dump(mode="json")},
        {"item": "rate", "value": "Produção declarada / defeitos auditados ou cobertura total / conclusivos (%)"},
        {"item": "date", "value": "Criação para produção e avaliação para qualidade, UTC."},
        {"item": "formal_rate", "value": "Pares formais / pares com consulta disponível (%)"},
        {"item": "modes", "value": "Um ticket pode pertencer a vários modos. Consolidado sem duplicatas."},
    ]}
    if kind == "csv":
        text = io.StringIO(newline="")
        writer = csv.writer(text, delimiter=";", quoting=csv.QUOTE_ALL)
        keys = list(dict.fromkeys(k for rows in tables.values() for row in rows for k in row))
        writer.writerow(["section", *keys])
        for section, rows in tables.items():
            for row in rows:
                values = [cell(row.get(k)) for k in keys]
                writer.writerow([section, *["'" + v if isinstance(v, str) and
                                v.lstrip().startswith(("=", "+", "-", "@")) else v for v in values]])
        return text.getvalue().encode("utf-8-sig")
    output = io.BytesIO()
    with xlsxwriter.Workbook(output, {"in_memory": True, "strings_to_formulas": False,
                                     "strings_to_urls": False}) as book:
        style = book.add_format({"bold": True, "font_color": "white", "bg_color": "#303044"})
        for name, rows in tables.items():
            sheet = book.add_worksheet(name)
            keys = list(dict.fromkeys(k for row in rows for k in row))
            sheet.freeze_panes(1, 1)
            sheet.write_row(0, 0, keys or ["Sem registros"], style)
            for i, key in enumerate(keys):
                sheet.set_column(i, i, 45 if key in ("title","behavior","reason","quote") else 19)
            for i, row in enumerate(rows, 1):
                sheet.write_row(i, 0, [cell(row.get(k)) for k in keys])
            if keys:
                sheet.autofilter(0, 0, len(rows), len(keys)-1)
    return output.getvalue()
