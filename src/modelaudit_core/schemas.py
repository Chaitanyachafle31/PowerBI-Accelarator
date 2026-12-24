"""Pydantic v2 intermediate representation (IR) and audit output schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SourceFormat = Literal["pbix", "pbit", "pbip"]
RuleCategory = Literal["Modeling", "Performance", "DAX", "Formatting"]
GradeBand = Literal["A", "B", "C", "D", "F"]


class ColumnIR(BaseModel):
    table_name: str
    name: str
    data_type: str | None = None
    is_hidden: bool | None = None
    is_key: bool | None = None
    is_calculated: bool = False
    expression: str | None = None
    # VertiPaq statistics (available for .pbix via pbixray only)
    cardinality: int | None = None
    dictionary_bytes: int | None = None
    hash_index_bytes: int | None = None
    data_size_bytes: int | None = None

    @property
    def total_bytes(self) -> int:
        return (
            (self.dictionary_bytes or 0)
            + (self.hash_index_bytes or 0)
            + (self.data_size_bytes or 0)
        )


class TableIR(BaseModel):
    name: str
    is_hidden: bool | None = None
    columns: list[ColumnIR] = Field(default_factory=list)
    row_count: int | None = None


class RelationshipIR(BaseModel):
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    is_active: bool = True
    cardinality: str | None = None
    cross_filtering: str | None = None
    from_key_count: int | None = None
    to_key_count: int | None = None
    rely_on_referential_integrity: bool | None = None


class MeasureIR(BaseModel):
    table_name: str
    name: str
    expression: str
    display_folder: str | None = None
    description: str | None = None
    format_string: str | None = None
    is_hidden: bool | None = None


class MetadataCapabilities(BaseModel):
    """Tracks which optional metadata fields the source parser actually exposed."""

    has_column_visibility: bool = False
    has_table_visibility: bool = False
    has_measure_format_string: bool = False
    has_vertipaq_stats: bool = False
    has_row_counts: bool = False
    has_power_query: bool = False


class ModelIR(BaseModel):
    """Normalized representation of a Power BI semantic model.

    Contains structural metadata and VertiPaq statistics only — never raw row data.
    """

    source_name: str
    source_format: SourceFormat
    file_size_bytes: int
    tables: list[TableIR] = Field(default_factory=list)
    relationships: list[RelationshipIR] = Field(default_factory=list)
    measures: list[MeasureIR] = Field(default_factory=list)
    power_query_expressions: dict[str, str] = Field(default_factory=dict)
    capabilities: MetadataCapabilities = Field(default_factory=MetadataCapabilities)
    parser_notes: list[str] = Field(default_factory=list)

    @property
    def column_map(self) -> dict[tuple[str, str], ColumnIR]:
        return {
            (table.name, col.name): col
            for table in self.tables
            for col in table.columns
        }


class Finding(BaseModel):
    rule_id: str
    rule_name: str
    category: RuleCategory
    severity: int = Field(ge=0, le=3, description="0=Info, 1=Medium, 2=High, 3=Critical")
    severity_label: Literal["Info", "Medium", "High", "Critical"]
    object_type: Literal["model", "table", "column", "relationship", "measure"]
    object_ref: str
    message: str
    recommendation: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class SkippedRule(BaseModel):
    rule_id: str
    rule_name: str
    reason: str


class CategoryScore(BaseModel):
    category: RuleCategory
    score: int = Field(ge=0, le=100)
    penalty: float
    finding_count: int


class ScoreSummary(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    grade: GradeBand
    total_penalty: float
    finding_count: int
    counts_by_severity: dict[str, int]
    category_scores: list[CategoryScore]


class ModelStats(BaseModel):
    table_count: int
    column_count: int
    relationship_count: int
    measure_count: int
    calculated_column_count: int
    power_query_count: int


class AuditReport(BaseModel):
    schema_version: str = "1.0.0"
    source_name: str
    source_format: SourceFormat
    file_size_bytes: int
    stats: ModelStats
    capabilities: MetadataCapabilities
    score: ScoreSummary
    findings: list[Finding]
    skipped_rules: list[SkippedRule]
    parser_notes: list[str] = Field(default_factory=list)
