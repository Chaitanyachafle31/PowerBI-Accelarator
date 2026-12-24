"""ModelAudit core library — deterministic Power BI semantic model auditing."""

from modelaudit_core.schemas import (
    AuditReport,
    CategoryScore,
    ColumnIR,
    Finding,
    MeasureIR,
    MetadataCapabilities,
    ModelIR,
    ModelStats,
    RelationshipIR,
    ScoreSummary,
    SkippedRule,
    TableIR,
)

__all__ = [
    "AuditReport",
    "CategoryScore",
    "ColumnIR",
    "Finding",
    "MeasureIR",
    "MetadataCapabilities",
    "ModelIR",
    "ModelStats",
    "RelationshipIR",
    "ScoreSummary",
    "SkippedRule",
    "TableIR",
]

__version__ = "0.1.0"
