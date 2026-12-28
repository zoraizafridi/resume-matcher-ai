"""Four-fifths adverse impact check."""


def evaluate_fairness(records, threshold):
    totals: dict[str, int] = {}
    passed: dict[str, int] = {}
    for record in records:
        group = record["group"]
        totals[group] = totals.get(group, 0) + 1
        passed[group] = passed.get(group, 0) + (record["score"] >= threshold)

    rates = {group: round(passed[group] / total, 3) for group, total in totals.items()}
    highest = max(rates.values(), default=0)
    ratio = round(min(rates.values()) / highest, 3) if highest > 0 else 1.0
    return {"selection_rates": rates, "impact_ratio": ratio, "passes_four_fifths": ratio >= 0.8}
