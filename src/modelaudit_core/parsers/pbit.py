"""Parser for Power BI Template (.pbit) files via stdlib zipfile + DataModelSchema."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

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
    SecurityError,
    ZipSafetyLimits,
    redact_m_secrets,
    validate_zip_archive,
)


def _join_expression(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(line) for line in value)
    return str(value)


def _decode_schema_bytes(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    # Power BI writes DataModelSchema as UTF-16-LE without BOM in most versions,
    # though UTF-8 is occasionally used by synthetic or third-party generators.
    if b"\x00" in raw[:64]:
        return raw.decode("utf-16-le")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("utf-16-le")


def _normalize_cardinality(from_card: str | None, to_card: str | None) -> str | None:
    if not from_card and not to_card:
        return None
    mapping = {"one": "1", "many": "*"}
    left = mapping.get((from_card or "many").lower(), from_card or "?")
    right = mapping.get((to_card or "one").lower(), to_card or "?")
    return f"{left}:{right}"


def parse_pbit(path: Path, *, zip_limits: ZipSafetyLimits = DEFAULT_ZIP_LIMITS) -> ModelIR:
    """Parse a .pbit archive into a normalized ModelIR."""
    infos = validate_zip_archive(path, limits=zip_limits)
    member_names = {info.filename for info in infos}
    schema_member = next(
        (name for name in member_names if name.lower() == "datamodelschema"),
        None,
    )
    if schema_member is None:
        raise SecurityError(
            f"Archive {path.name!r} does not contain a DataModelSchema entry."
        )

    with zipfile.ZipFile(path, "r") as zf:
        raw = zf.read(schema_member)

    data = json.loads(_decode_schema_bytes(raw))
    model_obj = data.get("model", data)

    tables: list[TableIR] = []
    measures: list[MeasureIR] = []
    power_query: dict[str, str] = {}

    for tbl in model_obj.get("tables", []):
        table_name = str(tbl.get("name", ""))
        columns: list[ColumnIR] = []

        for col in tbl.get("columns", []):
            col_expr_raw = col.get("expression")
            col_type = str(col.get("type", "")).lower()
            is_calc = col_type == "calculated" or col_expr_raw is not None
            columns.append(
                ColumnIR(
                    table_name=table_name,
                    name=str(col.get("name", "")),
                    data_type=str(col["dataType"]) if col.get("dataType") is not None else None,
                    is_hidden=bool(col.get("isHidden", False)),
                    is_key=bool(col.get("isKey", False)),
                    is_calculated=is_calc,
                    expression=_join_expression(col_expr_raw) if col_expr_raw is not None else None,
                )
            )

        for msr in tbl.get("measures", []):
            format_string = msr.get("formatString")
            measures.append(
                MeasureIR(
                    table_name=table_name,
                    name=str(msr.get("name", "")),
                    expression=_join_expression(msr.get("expression")),
                    display_folder=msr.get("displayFolder"),
                    description=msr.get("description"),
                    format_string=str(format_string) if format_string is not None else None,
                    is_hidden=bool(msr.get("isHidden", False)),
                )
            )

        for partition in tbl.get("partitions", []):
            source = partition.get("source") or {}
            if str(source.get("type", "")).lower() == "m":
                part_name = f"{table_name}::{partition.get('name', 'default')}"
                power_query[part_name] = redact_m_secrets(
                    _join_expression(source.get("expression"))
                )

        tables.append(
            TableIR(
                name=table_name,
                is_hidden=bool(tbl.get("isHidden", False)),
                columns=columns,
            )
        )

    for expr_obj in model_obj.get("expressions", []):
        name = str(expr_obj.get("name", ""))
        if name:
            power_query[f"expression::{name}"] = redact_m_secrets(
                _join_expression(expr_obj.get("expression"))
            )

    relationships: list[RelationshipIR] = []
    for rel in model_obj.get("relationships", []):
        relationships.append(
            RelationshipIR(
                from_table=str(rel.get("fromTable", "")),
                from_column=str(rel.get("fromColumn", "")),
                to_table=str(rel.get("toTable", "")),
                to_column=str(rel.get("toColumn", "")),
                # In TMSL, omitted isActive defaults to True; crossFilteringBehavior defaults
                # to oneDirection.
                is_active=bool(rel.get("isActive", True)),
                cardinality=_normalize_cardinality(
                    rel.get("fromCardinality"), rel.get("toCardinality")
                ),
                cross_filtering=str(rel.get("crossFilteringBehavior", "oneDirection")),
                rely_on_referential_integrity=bool(
                    rel.get("relyOnReferentialIntegrity", False)
                ),
            )
        )

    capabilities = MetadataCapabilities(
        has_column_visibility=True,
        has_table_visibility=True,
        has_measure_format_string=True,
        has_vertipaq_stats=False,
        has_row_counts=False,
        has_power_query=bool(power_query),
    )

    return ModelIR(
        source_name=path.name,
        source_format="pbit",
        file_size_bytes=path.stat().st_size,
        tables=tables,
        relationships=relationships,
        measures=measures,
        power_query_expressions=power_query,
        capabilities=capabilities,
        parser_notes=[
            "Parsed from .pbit DataModelSchema JSON; VertiPaq storage statistics are "
            "unavailable in template files."
        ],
    )
