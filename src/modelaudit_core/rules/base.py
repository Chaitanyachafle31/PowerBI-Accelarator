"""Base abstractions for deterministic best-practice rules."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from modelaudit_core.schemas import Finding, ModelIR, RuleCategory, SourceFormat
from modelaudit_core.scorer import SEVERITY_LABELS


@dataclass(frozen=True)
class RuleDefinition:
    rule_id: str
    name: str
    category: RuleCategory
    severity: int  # 0=Info, 1=Medium, 2=High, 3=Critical
    description: str
    recommendation: str
    applicable_formats: tuple[SourceFormat, ...]
    check: Callable[[ModelIR], list[Finding]]
    availability_guard: Callable[[ModelIR], str | None] | None = None

    def make_finding(
        self,
        *,
        object_type: Literal["model", "table", "column", "relationship", "measure"],
        object_ref: str,
        message: str,
        evidence: dict[str, Any] | None = None,
        recommendation: str | None = None,
    ) -> Finding:
        return Finding(
            rule_id=self.rule_id,
            rule_name=self.name,
            category=self.category,
            severity=self.severity,
            severity_label=SEVERITY_LABELS[self.severity],  # type: ignore[arg-type]
            object_type=object_type,
            object_ref=object_ref,
            message=message,
            recommendation=recommendation or self.recommendation,
            evidence=evidence or {},
        )
