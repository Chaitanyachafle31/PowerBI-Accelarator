"""Deterministic weighted health scorer (0–100) with category sub-scores."""

from __future__ import annotations

from collections import defaultdict

from modelaudit_core.schemas import CategoryScore, Finding, GradeBand, RuleCategory, ScoreSummary

SEVERITY_LABELS: dict[int, str] = {
    0: "Info",
    1: "Medium",
    2: "High",
    3: "Critical",
}

SEVERITY_WEIGHTS: dict[int, float] = {
    0: 0.0,
    1: 2.0,
    2: 5.0,
    3: 10.0,
}

# Cap penalty per rule so one repetitive anti-pattern does not crush the score alone.
MAX_PENALTY_PER_RULE: dict[int, float] = {
    0: 0.0,
    1: 10.0,
    2: 20.0,
    3: 30.0,
}

CATEGORIES: tuple[RuleCategory, ...] = ("Modeling", "Performance", "DAX", "Formatting")


def _grade_for_score(score: int) -> GradeBand:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def compute_score(findings: list[Finding]) -> ScoreSummary:
    """Compute a deterministic overall health score and per-category sub-scores."""
    counts_by_severity = {label: 0 for label in SEVERITY_LABELS.values()}
    penalties_by_rule: dict[str, float] = defaultdict(float)
    rule_severity: dict[str, int] = {}
    rule_category: dict[str, RuleCategory] = {}
    count_by_category: dict[RuleCategory, int] = {cat: 0 for cat in CATEGORIES}

    for finding in findings:
        counts_by_severity[finding.severity_label] += 1
        count_by_category[finding.category] += 1
        rule_id = finding.rule_id
        rule_severity[rule_id] = max(rule_severity.get(rule_id, 0), finding.severity)
        rule_category[rule_id] = finding.category
        penalties_by_rule[rule_id] += SEVERITY_WEIGHTS[finding.severity]

    capped_by_category: dict[RuleCategory, float] = {cat: 0.0 for cat in CATEGORIES}
    total_penalty = 0.0
    for rule_id in sorted(penalties_by_rule):
        sev = rule_severity[rule_id]
        capped = min(penalties_by_rule[rule_id], MAX_PENALTY_PER_RULE[sev])
        capped_by_category[rule_category[rule_id]] += capped
        total_penalty += capped

    overall_score = max(0, min(100, round(100.0 - total_penalty)))
    category_scores = [
        CategoryScore(
            category=cat,
            score=max(0, min(100, round(100.0 - capped_by_category[cat]))),
            penalty=round(capped_by_category[cat], 2),
            finding_count=count_by_category[cat],
        )
        for cat in CATEGORIES
    ]

    return ScoreSummary(
        overall_score=overall_score,
        grade=_grade_for_score(overall_score),
        total_penalty=round(total_penalty, 2),
        finding_count=len(findings),
        counts_by_severity=counts_by_severity,
        category_scores=category_scores,
    )
