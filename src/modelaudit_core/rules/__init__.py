"""Deterministic rule runner producing sorted, repeatable findings."""

from __future__ import annotations

from collections.abc import Sequence

from modelaudit_core.rules.base import RuleDefinition
from modelaudit_core.rules.builtin import ALL_RULES, RULE_MAP
from modelaudit_core.schemas import (
    AuditReport,
    Finding,
    ModelIR,
    ModelStats,
    SkippedRule,
)
from modelaudit_core.scorer import compute_score


def run_rules(
    model: ModelIR,
    rules: Sequence[RuleDefinition] = ALL_RULES,
) -> tuple[list[Finding], list[SkippedRule]]:
    """Execute rules deterministically against a normalized ModelIR."""
    findings: list[Finding] = []
    skipped: list[SkippedRule] = []

    for rule in rules:
        if model.source_format not in rule.applicable_formats:
            skipped.append(
                SkippedRule(
                    rule_id=rule.rule_id,
                    rule_name=rule.name,
                    reason=(
                        f"Rule applies to {list(rule.applicable_formats)}, "
                        f"not .{model.source_format}."
                    ),
                )
            )
            continue

        if rule.availability_guard is not None:
            reason = rule.availability_guard(model)
            if reason is not None:
                skipped.append(
                    SkippedRule(rule_id=rule.rule_id, rule_name=rule.name, reason=reason)
                )
                continue

        findings.extend(rule.check(model))

    # Stable deterministic ordering: highest severity first, then rule_id, then object_ref.
    findings.sort(key=lambda f: (-f.severity, f.rule_id, f.object_ref, f.message))
    skipped.sort(key=lambda s: s.rule_id)
    return findings, skipped


def audit_model(
    model: ModelIR,
    rules: Sequence[RuleDefinition] = ALL_RULES,
) -> AuditReport:
    """Run all rules and compute a full AuditReport for a parsed ModelIR."""
    findings, skipped = run_rules(model, rules)
    score = compute_score(findings)
    stats = ModelStats(
        table_count=len(model.tables),
        column_count=sum(len(t.columns) for t in model.tables),
        relationship_count=len(model.relationships),
        measure_count=len(model.measures),
        calculated_column_count=sum(
            1 for t in model.tables for c in t.columns if c.is_calculated
        ),
        power_query_count=len(model.power_query_expressions),
    )
    return AuditReport(
        source_name=model.source_name,
        source_format=model.source_format,
        file_size_bytes=model.file_size_bytes,
        stats=stats,
        capabilities=model.capabilities,
        score=score,
        findings=findings,
        skipped_rules=skipped,
        parser_notes=list(model.parser_notes),
    )


__all__ = ["ALL_RULES", "RULE_MAP", "RuleDefinition", "audit_model", "run_rules"]
