"""Pure aggregations used by both the reports UI and exports."""
from collections import Counter, defaultdict
from datetime import date

LEVELS = ["Total", "Parcial", "Ausente", "Inconclusiva"]
STATUS = dict(zip(["covered", "partially_covered", "not_covered", "inconclusive"], LEVELS))
LEVEL_CODES = dict(zip(["full", "partial", "missing", "inconclusive"], LEVELS))


def coverage_label(value):
    if value == "Não identificada":
        return "Ausente"
    return LEVEL_CODES.get(value, STATUS.get(value, value))


def percent(n, d):
    return round(100 * n / d, 2) if d else None


def period(row, unit):
    if unit == "release":
        return row.get("release") or "Sem versão"
    if not row.get("date"):
        return "Sem data"
    day = date.fromisoformat(row["date"])
    if unit == "week":
        year, week, _ = day.isocalendar()
        return f"{year}-W{week:02}"
    if unit == "quarter":
        return f"{day.year}-T{(day.month-1)//3+1}"
    return day.isoformat()[:4 if unit == "year" else 7]


def coverage(rows, key):
    values = Counter(coverage_label(row[key]) for row in rows)
    valid = sum(values[name] for name in LEVELS[:3])
    return {"indicator": key, "total": values["Total"], "partial": values["Parcial"],
            "missing": values["Ausente"], "uncertain": values["Inconclusiva"],
            "unavailable": len(rows)-valid-values["Inconclusiva"], "denominator": valid,
            "rate": percent(values["Total"], valid)}


def gap(row, priorities):
    pair = (row["requirements"], row["tests"])
    actions = []
    if pair[0] in ("Ausente", "Parcial"):
        actions.append("Revisar requisito")
    if pair[1] in ("Ausente", "Parcial"):
        actions.append("Revisar teste")
    if row["trace"] == "Vínculo ausente":
        actions.append("Conferir vínculo")
    if not actions:
        return None
    key = ("partial", "single", "both")[pair.count("Ausente")]
    return {**row, "priority": priorities[key], "action": " · ".join(actions),
            "order": ["both", "single", "partial"].index(key)}


def group_metrics(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    result = []
    for value, items in sorted(groups.items()):
        scores = [r["score"] for r in items if r["score"] is not None]
        result.append({key: value, "count": len(items),
                       "score": round(sum(scores)/len(scores), 2) if scores else None,
                       "requirements": coverage(items, "requirements")["rate"],
                       "tests": coverage(items, "tests")["rate"],
                       "failures": sum(bool(r["failure"]) for r in items)})
    return result


def escapes(rows, selected_mode=None):
    groups = defaultdict(dict)
    for row in rows:
        for mode in ["Consolidado", *row["modes"]]:
            if selected_mode and mode not in ("Consolidado", selected_mode):
                continue
            groups[row["period"], mode][row["ticket"]] = row
    output = []
    for (bucket, mode), tickets in sorted(groups.items()):
        items = list(tickets.values())
        n = len(items)
        declared = sum(r["field"] == "Sim" for r in items)
        possible = sum(r["classification"] in ("missing", "incorrect") and
                       r["review"] == "Pendente" for r in items)
        confirmed = sum(r["review"] == "Confirmado" for r in items)
        touched = sum(r["classification"] in ("missing","incorrect","conflict") for r in items)
        resolved = [r["resolution_days"] for r in items if r.get("resolution_days") is not None
                    and r["field"] == "Sim"]
        validated = sum(r["review"] == "Confirmado" or
                        (r["review"] == "Pendente" and r["field"] == "Sim") for r in items)
        output.append(dict(adjusted=validated, period=bucket, mode=mode, count=n, declared=declared,
                           potential=possible, confirmed=confirmed,
                           divergence=touched, divergence_rate=percent(touched,n),
                           potential_rate=percent(validated+possible,n),
                           resolution_days=round(sum(resolved)/len(resolved),1) if resolved else None,
                           filled=percent(sum(r["field"] != "Sem informação" for r in items), n),
                           rate=percent(declared, n)))
    return output
