"""Deterministic relationship-graph and VertiPaq footprint builders."""

from __future__ import annotations

import re

from modelaudit_api.schemas import ColumnStatItem, GraphEdge, GraphNode, ModelGraph, TableRole
from modelaudit_core.schemas import AuditReport, ModelIR

_AUTO_DATE_PREFIXES = ("LocalDateTable_", "DateTableTemplate_")


def _is_auto_date_table(table_name: str) -> bool:
    return table_name.startswith(_AUTO_DATE_PREFIXES)


def _is_bidirectional(cross_filtering: str | None) -> bool:
    if not cross_filtering:
        return False
    norm = re.sub(r"[^a-z]", "", cross_filtering.lower())
    return norm in {"both", "bothdirections", "bothdirection"}


def _is_many_to_many(cardinality: str | None) -> bool:
    if not cardinality:
        return False
    norm = cardinality.strip().lower().replace(" ", "")
    return norm in {"*:*", "many:many", "manytomany", "m:m"}


def _extract_finding_table(object_ref: str, table_names: set[str]) -> str | None:
    if object_ref in table_names:
        return object_ref
    if object_ref.startswith("'"):
        end = object_ref.find("'", 1)
        if end != -1:
            candidate = object_ref[1:end]
            if candidate in table_names:
                return candidate
    return None


def build_model_graph(model: ModelIR, report: AuditReport) -> ModelGraph:
    """Build a structural table/relationship graph with zero raw row data."""
    table_names = {t.name for t in model.tables}
    from_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    to_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    biz_from_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    biz_to_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    fk_cols_by_table: dict[str, set[str]] = {t.name: set() for t in model.tables}
    auto_fk_cols_by_table: dict[str, set[str]] = {t.name: set() for t in model.tables}
    pk_cols_by_table: dict[str, set[str]] = {t.name: set() for t in model.tables}
    measure_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    finding_counts: dict[str, int] = {t.name: 0 for t in model.tables}
    max_sev: dict[str, int | None] = {t.name: None for t in model.tables}

    for msr in model.measures:
        if msr.table_name in measure_counts:
            measure_counts[msr.table_name] += 1

    for finding in report.findings:
        if finding.object_type == "model":
            continue
        tname = _extract_finding_table(finding.object_ref, table_names)
        if tname is not None:
            finding_counts[tname] += 1
            current = max_sev[tname]
            if current is None or finding.severity > current:
                max_sev[tname] = finding.severity

    edges: list[GraphEdge] = []
    for idx, rel in enumerate(
        sorted(
            model.relationships,
            key=lambda r: (r.from_table, r.from_column, r.to_table, r.to_column),
        )
    ):
        is_auto_edge = _is_auto_date_table(rel.from_table) or _is_auto_date_table(rel.to_table)
        if rel.from_table in from_counts:
            from_counts[rel.from_table] += 1
            if is_auto_edge:
                auto_fk_cols_by_table[rel.from_table].add(rel.from_column)
            else:
                biz_from_counts[rel.from_table] += 1
                fk_cols_by_table[rel.from_table].add(rel.from_column)
        if rel.to_table in to_counts:
            to_counts[rel.to_table] += 1
            if not is_auto_edge:
                biz_to_counts[rel.to_table] += 1
            pk_cols_by_table[rel.to_table].add(rel.to_column)

        is_bidir = _is_bidirectional(rel.cross_filtering)
        is_m2m = _is_many_to_many(rel.cardinality)
        edges.append(
            GraphEdge(
                id=f"rel-{idx}-{rel.from_table}.{rel.from_column}-{rel.to_table}.{rel.to_column}",
                from_table=rel.from_table,
                from_column=rel.from_column,
                to_table=rel.to_table,
                to_column=rel.to_column,
                cardinality=rel.cardinality,
                cross_filtering=rel.cross_filtering,
                is_active=rel.is_active,
                is_bidirectional=is_bidir,
                is_many_to_many=is_m2m,
                has_issue=is_bidir or is_m2m,
            )
        )

    nodes: list[GraphNode] = []
    for table in sorted(model.tables, key=lambda t: t.name):
        is_auto = _is_auto_date_table(table.name)
        degree = from_counts[table.name] + to_counts[table.name]
        is_disconnected = degree == 0
        non_hidden_cols = [c for c in table.columns if c.is_hidden is not True]
        m_count = measure_counts[table.name]
        is_measures_only = (
            is_disconnected
            and m_count > 0
            and len(table.columns) <= 1
            and len(non_hidden_cols) == 0
        )

        role: TableRole
        if is_auto:
            role = "auto_date"
        elif is_measures_only:
            role = "measures"
        elif is_disconnected:
            role = "disconnected"
        elif biz_from_counts[table.name] > biz_to_counts[table.name]:
            role = "fact"
        elif biz_from_counts[table.name] == 0 and biz_to_counts[table.name] == 0:
            role = "fact" if from_counts[table.name] > to_counts[table.name] else "dimension"
        else:
            role = "dimension"

        key_cols = sorted(
            {c.name for c in table.columns if c.is_key} | pk_cols_by_table[table.name]
        )
        ordered_fks = sorted(fk_cols_by_table[table.name]) + sorted(
            auto_fk_cols_by_table[table.name] - fk_cols_by_table[table.name]
        )
        total_bytes = sum(c.total_bytes for c in table.columns)
        calc_count = sum(1 for c in table.columns if c.is_calculated)

        nodes.append(
            GraphNode(
                id=table.name,
                name=table.name,
                role=role,
                is_hidden=table.is_hidden,
                column_count=len(table.columns),
                calculated_column_count=calc_count,
                measure_count=m_count,
                row_count=table.row_count,
                total_bytes=total_bytes,
                is_disconnected=is_disconnected,
                is_auto_date=is_auto,
                finding_count=finding_counts[table.name],
                max_severity=max_sev[table.name],
                key_columns=key_cols[:12],
                foreign_key_columns=ordered_fks[:12],
            )
        )

    return ModelGraph(nodes=nodes, edges=edges)


def build_top_columns(model: ModelIR, limit: int = 25) -> list[ColumnStatItem]:
    """Return top columns by VertiPaq footprint when available (no raw row data)."""
    if not model.capabilities.has_vertipaq_stats:
        return []

    items = [
        ColumnStatItem(
            table_name=table.name,
            column_name=col.name,
            data_type=col.data_type,
            cardinality=col.cardinality,
            dictionary_bytes=col.dictionary_bytes,
            hash_index_bytes=col.hash_index_bytes,
            data_size_bytes=col.data_size_bytes,
            total_bytes=col.total_bytes,
            is_hidden=col.is_hidden,
            is_calculated=col.is_calculated,
        )
        for table in model.tables
        for col in table.columns
        if not _is_auto_date_table(table.name)
    ]
    items.sort(
        key=lambda c: (-c.total_bytes, -(c.cardinality or 0), c.table_name, c.column_name)
    )
    return items[:limit]
