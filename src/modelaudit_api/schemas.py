"""Pydantic v2 API response schemas for ModelAudit Phase 2."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from modelaudit_core.schemas import AuditReport, RuleCategory, SourceFormat

TableRole = Literal["fact", "dimension", "disconnected", "auto_date", "measures"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    api_version: str
    core_version: str
    max_upload_bytes: int
    supported_formats: list[SourceFormat]


class RuleMetadata(BaseModel):
    rule_id: str
    name: str
    category: RuleCategory
    severity: int = Field(ge=0, le=3)
    severity_label: str
    description: str
    recommendation: str
    applicable_formats: list[SourceFormat]


class GraphNode(BaseModel):
    id: str
    name: str
    role: TableRole
    is_hidden: bool | None = None
    column_count: int
    calculated_column_count: int
    measure_count: int
    row_count: int | None = None
    total_bytes: int = 0
    is_disconnected: bool = False
    is_auto_date: bool = False
    finding_count: int = 0
    max_severity: int | None = None
    key_columns: list[str] = Field(default_factory=list)
    foreign_key_columns: list[str] = Field(default_factory=list)


class GraphEdge(BaseModel):
    id: str
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    cardinality: str | None = None
    cross_filtering: str | None = None
    is_active: bool = True
    is_bidirectional: bool = False
    is_many_to_many: bool = False
    has_issue: bool = False


class ModelGraph(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


class ColumnStatItem(BaseModel):
    table_name: str
    column_name: str
    data_type: str | None = None
    cardinality: int | None = None
    dictionary_bytes: int | None = None
    hash_index_bytes: int | None = None
    data_size_bytes: int | None = None
    total_bytes: int = 0
    is_hidden: bool | None = None
    is_calculated: bool = False


class AuditResponse(BaseModel):
    report: AuditReport
    graph: ModelGraph
    top_columns: list[ColumnStatItem] = Field(default_factory=list)
    processing_ms: float
