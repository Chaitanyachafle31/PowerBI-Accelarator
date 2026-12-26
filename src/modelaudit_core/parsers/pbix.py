"""Parser for Power BI Desktop (.pbix) files via pbixray."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from pbixray import PBIXRay

from modelaudit_core.schemas import (
    ColumnIR,
    MeasureIR,
    MetadataCapabilities,
    ModelIR,
    RelationshipIR,
    TableIR,
)
from modelaudit_core.security import (
    DEFAULT_ZIP_LIMITS,
    ZipSafetyLimits,
    redact_m_secrets,
    validate_zip_archive,
)


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, (list, tuple, set, dict)):
        return False
    try:
        result = pd.isna(value)
        if isinstance(result, bool):
            return result
        item = getattr(result, "item", None)
        return bool(item()) if callable(item) else False
    except (TypeError, ValueError):
        return False


def _safe_str(value: Any) -> str | None:
    if _is_missing(value):
        return None
    text = str(value)
    return text if text != "" else None


def _safe_int(value: Any) -> int | None:
    if _is_missing(value):
        return None
    return int(value)


def _safe_bool(value: Any) -> bool | None:
    if _is_missing(value):
        return None
    return bool(value)


def _df_attr(model: PBIXRay, attr: str) -> pd.DataFrame:
    if not hasattr(model, attr):
        return pd.DataFrame()
    val = getattr(model, attr)
    return val if isinstance(val, pd.DataFrame) else pd.DataFrame()


def parse_pbix(path: Path, *, zip_limits: ZipSafetyLimits = DEFAULT_ZIP_LIMITS) -> ModelIR:
    """Parse a .pbix archive into a normalized ModelIR using pbixray (on_disk=True).

    Reads structural metadata, DAX expressions, relationships, redacted M scripts,
    and VertiPaq statistics only — never materializes or persists raw table rows.
    """
    # Validate archive structure before handing it to pbixray/xpress decompression.
    validate_zip_archive(path, limits=zip_limits)

    pbix = PBIXRay(str(path), on_disk=True)
    try:
        schema_df = _df_attr(pbix, "schema")
        stats_df = _df_attr(pbix, "statistics")
        rels_df = _df_attr(pbix, "relationships")
        measures_df = _df_attr(pbix, "dax_measures")
        dax_cols_df = _df_attr(pbix, "dax_columns")
        pq_df = _df_attr(pbix, "power_query")
        tm_tables_df = _df_attr(pbix, "tmschema_tables")
        tm_cols_df = _df_attr(pbix, "tmschema_columns")
        meta_df = _df_attr(pbix, "metadata")

        # Build lookup maps from optional TMSCHEMA metadata (pbixray >= 0.15).
        table_hidden_map: dict[str, bool] = {}
        has_table_visibility = (
            not tm_tables_df.empty
            and {"Name", "IsHidden"}.issubset(tm_tables_df.columns)
        )
        if has_table_visibility:
            for row in tm_tables_df.itertuples(index=False):
                name = _safe_str(getattr(row, "Name", None))
                hidden = _safe_bool(getattr(row, "IsHidden", None))
                if name is not None and hidden is not None:
                    table_hidden_map[name] = hidden

        col_meta_map: dict[tuple[str, str], dict[str, Any]] = {}
        has_col_visibility = (
            not tm_cols_df.empty
            and {"TableName", "Name", "IsHidden"}.issubset(tm_cols_df.columns)
        )
        if has_col_visibility:
            for row in tm_cols_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None))
                c_name = _safe_str(getattr(row, "Name", None))
                if not t_name or not c_name or t_name.startswith(("H$", "R$", "U$")):
                    continue
                col_meta_map[(t_name.lower(), c_name.lower())] = {
                    "is_hidden": _safe_bool(getattr(row, "IsHidden", None)),
                    "is_key": _safe_bool(getattr(row, "IsKey", None))
                    if "IsKey" in tm_cols_df.columns
                    else None,
                    "data_type": _safe_str(getattr(row, "DataType", None))
                    if "DataType" in tm_cols_df.columns
                    else None,
                }

        # VertiPaq statistics lookup.
        stats_map: dict[tuple[str, str], dict[str, int | None]] = {}
        has_vertipaq_stats = (
            not stats_df.empty
            and {"TableName", "ColumnName", "Cardinality"}.issubset(stats_df.columns)
        )
        if has_vertipaq_stats:
            for row in stats_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None))
                c_name = _safe_str(getattr(row, "ColumnName", None))
                if not t_name or not c_name:
                    continue
                stats_map[(t_name.lower(), c_name.lower())] = {
                    "cardinality": _safe_int(getattr(row, "Cardinality", None)),
                    "dictionary_bytes": _safe_int(getattr(row, "Dictionary", None))
                    if "Dictionary" in stats_df.columns
                    else None,
                    "hash_index_bytes": _safe_int(getattr(row, "HashIndex", None))
                    if "HashIndex" in stats_df.columns
                    else None,
                    "data_size_bytes": _safe_int(getattr(row, "DataSize", None))
                    if "DataSize" in stats_df.columns
                    else None,
                }

        # Calculated columns lookup.
        calc_col_map: dict[tuple[str, str], str] = {}
        if not dax_cols_df.empty and {"TableName", "ColumnName", "Expression"}.issubset(
            dax_cols_df.columns
        ):
            for row in dax_cols_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None))
                c_name = _safe_str(getattr(row, "ColumnName", None))
                expr = _safe_str(getattr(row, "Expression", None)) or ""
                if t_name and c_name:
                    calc_col_map[(t_name.lower(), c_name.lower())] = expr

        # Build tables & columns deterministically sorted by name.
        columns_by_table: dict[str, list[ColumnIR]] = {}
        raw_tables = sorted(str(t) for t in (pbix.tables if pbix.tables is not None else []))
        for t_name in raw_tables:
            columns_by_table[t_name] = []

        if not schema_df.empty and {"TableName", "ColumnName"}.issubset(schema_df.columns):
            for row in schema_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None))
                c_name = _safe_str(getattr(row, "ColumnName", None))
                if not t_name or not c_name:
                    continue
                key = (t_name.lower(), c_name.lower())
                c_meta = col_meta_map.get(key, {})
                c_stats = stats_map.get(key, {})
                calc_expr = calc_col_map.get(key)
                pandas_dtype = (
                    _safe_str(getattr(row, "PandasDataType", None))
                    if "PandasDataType" in schema_df.columns
                    else None
                )
                columns_by_table.setdefault(t_name, []).append(
                    ColumnIR(
                        table_name=t_name,
                        name=c_name,
                        data_type=pandas_dtype or c_meta.get("data_type"),
                        is_hidden=c_meta.get("is_hidden"),
                        is_key=c_meta.get("is_key"),
                        is_calculated=key in calc_col_map,
                        expression=calc_expr,
                        cardinality=c_stats.get("cardinality"),
                        dictionary_bytes=c_stats.get("dictionary_bytes"),
                        hash_index_bytes=c_stats.get("hash_index_bytes"),
                        data_size_bytes=c_stats.get("data_size_bytes"),
                    )
                )

        tables = [
            TableIR(
                name=t_name,
                is_hidden=table_hidden_map.get(t_name),
                columns=sorted(columns_by_table[t_name], key=lambda c: c.name),
            )
            for t_name in sorted(columns_by_table)
        ]

        # Build relationships.
        relationships: list[RelationshipIR] = []
        if not rels_df.empty:
            for row in rels_df.itertuples(index=False):
                from_table = _safe_str(getattr(row, "FromTableName", None)) or ""
                from_col = _safe_str(getattr(row, "FromColumnName", None)) or ""
                to_table = _safe_str(getattr(row, "ToTableName", None)) or ""
                to_col = _safe_str(getattr(row, "ToColumnName", None)) or ""
                is_active = _safe_bool(getattr(row, "IsActive", None))
                relationships.append(
                    RelationshipIR(
                        from_table=from_table,
                        from_column=from_col,
                        to_table=to_table,
                        to_column=to_col,
                        is_active=True if is_active is None else is_active,
                        cardinality=_safe_str(getattr(row, "Cardinality", None))
                        if "Cardinality" in rels_df.columns
                        else None,
                        cross_filtering=_safe_str(getattr(row, "CrossFilteringBehavior", None))
                        if "CrossFilteringBehavior" in rels_df.columns
                        else None,
                        from_key_count=_safe_int(getattr(row, "FromKeyCount", None))
                        if "FromKeyCount" in rels_df.columns
                        else None,
                        to_key_count=_safe_int(getattr(row, "ToKeyCount", None))
                        if "ToKeyCount" in rels_df.columns
                        else None,
                        rely_on_referential_integrity=_safe_bool(
                            getattr(row, "RelyOnReferentialIntegrity", None)
                        )
                        if "RelyOnReferentialIntegrity" in rels_df.columns
                        else None,
                    )
                )
            relationships.sort(
                key=lambda r: (r.from_table, r.from_column, r.to_table, r.to_column)
            )

        # Build measures (note: check dynamically if pbixray exposes FormatString/IsHidden).
        has_measure_format = not measures_df.empty and "FormatString" in measures_df.columns
        measures: list[MeasureIR] = []
        if not measures_df.empty:
            for row in measures_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None)) or ""
                m_name = _safe_str(getattr(row, "Name", None)) or ""
                expr = _safe_str(getattr(row, "Expression", None)) or ""
                measures.append(
                    MeasureIR(
                        table_name=t_name,
                        name=m_name,
                        expression=expr,
                        display_folder=_safe_str(getattr(row, "DisplayFolder", None))
                        if "DisplayFolder" in measures_df.columns
                        else None,
                        description=_safe_str(getattr(row, "Description", None))
                        if "Description" in measures_df.columns
                        else None,
                        format_string=_safe_str(getattr(row, "FormatString", None))
                        if has_measure_format
                        else None,
                        is_hidden=_safe_bool(getattr(row, "IsHidden", None))
                        if "IsHidden" in measures_df.columns
                        else None,
                    )
                )
            measures.sort(key=lambda m: (m.table_name, m.name))

        # Power Query (M) scripts with credential redaction.
        power_query: dict[str, str] = {}
        if not pq_df.empty and {"TableName", "Expression"}.issubset(pq_df.columns):
            for row in pq_df.itertuples(index=False):
                t_name = _safe_str(getattr(row, "TableName", None)) or ""
                expr = _safe_str(getattr(row, "Expression", None)) or ""
                if t_name:
                    power_query[t_name] = redact_m_secrets(expr)
            power_query = dict(sorted(power_query.items()))

        notes: list[str] = []
        if not meta_df.empty and {"Name", "Value"}.issubset(meta_df.columns):
            for row in meta_df.itertuples(index=False):
                if getattr(row, "Name", None) == "__PBI_TimeIntelligenceEnabled":
                    notes.append(f"__PBI_TimeIntelligenceEnabled={getattr(row, 'Value', None)}")
        if not has_measure_format:
            notes.append(
                "pbixray did not expose measure FormatString; FMT_MEASURE_MISSING_FORMAT skipped."
            )

        capabilities = MetadataCapabilities(
            has_column_visibility=has_col_visibility,
            has_table_visibility=has_table_visibility,
            has_measure_format_string=has_measure_format,
            has_vertipaq_stats=has_vertipaq_stats,
            has_row_counts=False,
            has_power_query=bool(power_query),
        )

        return ModelIR(
            source_name=path.name,
            source_format="pbix",
            file_size_bytes=path.stat().st_size,
            tables=tables,
            relationships=relationships,
            measures=measures,
            power_query_expressions=power_query,
            capabilities=capabilities,
            parser_notes=notes,
        )
    finally:
        pbix.close()
