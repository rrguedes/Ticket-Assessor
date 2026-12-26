"""Measure agreement and recall against explicitly reviewed scenarios only."""

from collections import defaultdict

from app.schemas.scenario import ScenarioReport, ScenarioReview


def metrics(samples):
    samples = list(samples)
    summary = {"samples": len(samples)}
    for kind in ("requirements", "tests"):
        labeled = correct = hits = expected = false_gaps = false_coverage = 0
        for result, review in samples:
            reference = getattr(review, kind)
            if kind == "requirements":
                predicted = result.requirements.status
                candidates = {r.requirement_id for r in result.requirements.candidates}
                ids = set(review.requirement_ids)
            else:
                predicted = result.test_status
                candidates = {c.case_id for c in result.cases}
                ids = set(review.case_ids)
            if reference == "inconclusive":
                continue
            labeled += 1
            correct += predicted == reference
            false_gaps += predicted == "not_covered" and reference != "not_covered"
            false_coverage += predicted == "covered" and reference != "covered"
            expected += len(ids)
            hits += len(ids & candidates)
        summary[kind] = {
            "labeled": labeled, "correct": correct, "expected": expected, "hits": hits,
            "accuracy": correct / labeled if labeled else None,
            "recall": hits / expected if expected else None,
            "false_gaps": false_gaps, "false_coverage": false_coverage,
        }
    summary["mean_seconds"] = (
        sum(r.duration_seconds for r, _ in samples) / len(samples) if samples else None
    )
    return summary


def reviewed(rows, project):
    for data, reviews in rows:
        if data["project"].casefold() != project.casefold():
            continue
        report = ScenarioReport.model_validate(data)
        for index, value in reviews.items():
            yield report, report.results[int(index)], ScenarioReview.model_validate(value)


def benchmark(rows, project):
    groups = defaultdict(list)
    for report, result, review in reviewed(rows, project):
        groups[report.model, report.embedding_model, report.prompt_version].append((result, review))
    return [
        dict(model=model, embedding_model=embedding, prompt_version=prompt, **metrics(samples))
        for (model, embedding, prompt), samples in groups.items()
    ]
