"""Parser for Power BI Project (.pbip) and TMDL semantic-model folders."""

from __future__ import annotations

import json
import re
from pathlib import Path

from modelaudit_core.schemas import (
    ColumnIR,
    MeasureIR,
    MetadataCapabilities,
    ModelIR,
    RelationshipIR,
    TableIR,
)
from modelaudit_core.security import SecurityError, redact_m_secrets

_HEADER_RE = re.compile(
    r"^(table|column|measure|partition|relationship|expression)\s+(.+?)(?:\s*=\s*(.*))?$"
)
_PROP_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$")
_OBJECT_PROPS = frozenset(
    {
        "annotation",
        "dataCategory",
        "dataType",
        "description",
        "displayFolder",
        "expression",
        "formatString",
        "isAvailableInMDX",
        "isHidden",
        "isKey",
        "isNameInferred",
        "isNullable",
        "isPrivate",
        "isUnique",
        "lineageTag",
        "mode",
        "sortByColumn",
        "source",
        "sourceColumn",
        "sourceLineageTag",
        "sourceProviderType",
        "summarizeBy",
    }
)


def _is_tmdl_property_line(stripped: str) -> bool:
    if stripped in {"isHidden", "isKey", "isUnique", "isPrivate", "isNameInferred"}:
        return True
    if stripped.startswith(("annotation ", "changedProperty ", "variation ", "hierarchy ")):
        return True
    prop = _PROP_RE.match(stripped)
    return bool(prop and prop.group(1) in _OBJECT_PROPS)


def _unquote_tmdl(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1].replace('""', '"')
    return text


def _split_table_column(ref: str) -> tuple[str, str]:
    """Split a TMDL column ref like `'Sales Table'.'Order Date'` or `Sales.Amount`."""
    text = ref.strip()
    if text.startswith("'"):
        i = 1
        chars: list[str] = []
        while i < len(text):
            if text[i] == "'":
                if i + 1 < len(text) and text[i + 1] == "'":
                    chars.append("'")
                    i += 2
                    continue
                i += 1
                break
            chars.append(text[i])
            i += 1
        table = "".join(chars)
        rest = text[i:].lstrip()
        if rest.startswith("."):
            return table, _unquote_tmdl(rest[1:])
        return table, ""

    if "." in text:
        table, col = text.split(".", 1)
        return _unquote_tmdl(table), _unquote_tmdl(col)
    return _unquote_tmdl(text), ""


def _parse_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    norm = raw.strip().lower()
    if norm == "true":
        return True
    if norm == "false":
        return False
    return None


def _indent_level(line: str) -> int:
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip(" "))


def _collect_block_lines(
    lines: list[str],
    start_idx: int,
    parent_indent: int,
    *,
    stop_at_property: bool = False,
) -> tuple[str, int]:
    """Collect indented continuation lines belonging to a TMDL expression/block."""
    block: list[str] = []
    idx = start_idx
    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        if not stripped:
            block.append("")
            idx += 1
            continue
        if _indent_level(raw) <= parent_indent:
            break
        if stop_at_property and _is_tmdl_property_line(stripped):
            break
        block.append(stripped)
        idx += 1
    while block and block[-1] == "":
        block.pop()
    return "\n".join(block), idx


def _parse_expression_value(
    inline_rhs: str | None,
    lines: list[str],
    next_idx: int,
    header_indent: int,
    *,
    stop_at_property: bool = False,
) -> tuple[str, int]:
    rhs = (inline_rhs or "").strip()
    if rhs == "```":
        fenced: list[str] = []
        idx = next_idx
        while idx < len(lines):
            if lines[idx].strip() == "```":
                return "\n".join(fenced), idx + 1
            fenced.append(lines[idx])
            idx += 1
        return "\n".join(fenced), idx
    if rhs:
        cont, idx = _collect_block_lines(
            lines, next_idx, header_indent, stop_at_property=stop_at_property
        )
        return (f"{rhs}\n{cont}" if cont else rhs), idx
    return _collect_block_lines(
        lines, next_idx, header_indent, stop_at_property=stop_at_property
    )


def _strip_description(lines: list[str], idx: int) -> tuple[str | None, int]:
    comments: list[str] = []
    while idx < len(lines) and lines[idx].lstrip().startswith("///"):
        comments.append(lines[idx].lstrip()[3:].strip())
        idx += 1
    return ("\n".join(comments) if comments else None), idx


def _resolve_definition_dir(path: Path) -> Path:
    """Resolve a .pbip file, *.SemanticModel folder, or definition/ folder."""
    if path.is_file():
        if path.suffix.lower() != ".pbip":
            raise ValueError(f"Expected a .pbip file or TMDL directory, got: {path.name}")
        try:
            manifest = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SecurityError(f"Invalid .pbip manifest {path.name!r}: {exc}") from exc

        base = path.parent.resolve()
        # Look for an explicit report -> dataset/semanticModel reference or sibling folder.
        candidates: list[Path] = []
        for item in manifest.get("artifacts", []):
            report_info = item.get("report") if isinstance(item, dict) else None
            rel = report_info.get("path") if isinstance(report_info, dict) else None
            if isinstance(rel, str):
                report_dir = (base / rel).resolve()
                stem = report_dir.name
                if stem.endswith(".Report"):
                    prefix = stem[: -len(".Report")]
                    candidates.append(base / f"{prefix}.SemanticModel" / "definition")
                    candidates.append(base / f"{prefix}.Dataset" / "definition")

        candidates.extend(sorted(base.glob("*.SemanticModel/definition")))
        candidates.extend(sorted(base.glob("*.Dataset/definition")))
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved.is_dir():
                if not resolved.is_relative_to(base):
                    raise SecurityError(
                        f"Resolved TMDL directory escapes project root: {resolved}"
                    )
                return resolved
        raise FileNotFoundError(
            f"Could not locate a SemanticModel/definition TMDL directory for {path.name}."
        )

    if path.is_dir():
        if (path / "tables").is_dir() or (path / "relationships.tmdl").is_file():
            return path.resolve()
        direct = path / "definition"
        if direct.is_dir():
            return direct.resolve()
        matches = sorted(path.glob("*.SemanticModel/definition")) + sorted(
            path.glob("*.Dataset/definition")
        )
        if matches:
            return matches[0].resolve()
        raise FileNotFoundError(
            f"Directory {path} does not contain TMDL definitions (tables/ or relationships.tmdl)."
        )

    raise FileNotFoundError(f"PBIP/TMDL path not found: {path}")


def _parse_table_tmdl(path: Path) -> tuple[TableIR, list[MeasureIR], dict[str, str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    table_name = path.stem
    table_hidden: bool | None = None
    columns: list[ColumnIR] = []
    measures: list[MeasureIR] = []
    power_query: dict[str, str] = {}

    idx = 0
    pending_desc: str | None = None
    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        if not stripped:
            idx += 1
            continue
        if stripped.startswith("///"):
            pending_desc, idx = _strip_description(lines, idx)
            continue

        indent = _indent_level(raw)
        header_match = _HEADER_RE.match(stripped)
        if header_match:
            kind, raw_name, rhs = header_match.groups()
            name = _unquote_tmdl(raw_name)

            if kind == "table" and indent == 0:
                table_name = name
                pending_desc = None
                idx += 1
                while idx < len(lines):
                    sub = lines[idx]
                    sub_s = sub.strip()
                    if not sub_s:
                        idx += 1
                        continue
                    if _indent_level(sub) <= indent:
                        break
                    prop = _PROP_RE.match(sub_s)
                    if prop and prop.group(1) == "isHidden":
                        table_hidden = _parse_bool(prop.group(2))
                        idx += 1
                        continue
                    if sub_s == "isHidden":
                        table_hidden = True
                        idx += 1
                        continue
                    # Stop at nested object definitions so outer loop parses them.
                    if _HEADER_RE.match(sub_s) or sub_s.startswith("///"):
                        break
                    idx += 1
                continue

            if kind == "column":
                col_expr: str | None = None
                if rhs is not None:
                    col_expr, idx = _parse_expression_value(
                        rhs, lines, idx + 1, indent, stop_at_property=True
                    )
                else:
                    idx += 1
                data_type: str | None = None
                is_hidden = False
                is_key = False
                while idx < len(lines):
                    sub = lines[idx]
                    sub_s = sub.strip()
                    if not sub_s:
                        idx += 1
                        continue
                    if _indent_level(sub) <= indent:
                        break
                    if sub_s == "isHidden":
                        is_hidden = True
                    elif sub_s == "isKey":
                        is_key = True
                    else:
                        prop = _PROP_RE.match(sub_s)
                        if prop:
                            key, val = prop.group(1), prop.group(2).strip()
                            if key == "dataType":
                                data_type = val
                            elif key == "isHidden":
                                parsed = _parse_bool(val)
                                is_hidden = bool(parsed) if parsed is not None else is_hidden
                            elif key == "isKey":
                                parsed = _parse_bool(val)
                                is_key = bool(parsed) if parsed is not None else is_key
                    idx += 1
                columns.append(
                    ColumnIR(
                        table_name=table_name,
                        name=name,
                        data_type=data_type,
                        is_hidden=is_hidden,
                        is_key=is_key,
                        is_calculated=col_expr is not None,
                        expression=col_expr,
                    )
                )
                pending_desc = None
                continue

            if kind == "measure":
                msr_expr, idx = _parse_expression_value(
                    rhs, lines, idx + 1, indent, stop_at_property=True
                )
                format_string: str | None = None
                display_folder: str | None = None
                is_hidden = False
                msr_desc = pending_desc
                pending_desc = None
                while idx < len(lines):
                    sub = lines[idx]
                    sub_s = sub.strip()
                    if not sub_s:
                        idx += 1
                        continue
                    if _indent_level(sub) <= indent:
                        break
                    if sub_s == "isHidden":
                        is_hidden = True
                    else:
                        prop = _PROP_RE.match(sub_s)
                        if prop:
                            key, val = prop.group(1), prop.group(2).strip()
                            if key == "formatString":
                                format_string = _unquote_tmdl(val)
                            elif key == "displayFolder":
                                display_folder = _unquote_tmdl(val)
                            elif key == "isHidden":
                                parsed = _parse_bool(val)
                                is_hidden = bool(parsed) if parsed is not None else is_hidden
                            elif key == "description" and not msr_desc:
                                msr_desc = _unquote_tmdl(val)
                    idx += 1
                measures.append(
                    MeasureIR(
                        table_name=table_name,
                        name=name,
                        expression=msr_expr.strip(),
                        display_folder=display_folder,
                        description=msr_desc,
                        format_string=format_string,
                        is_hidden=is_hidden,
                    )
                )
                continue

            if kind == "partition":
                part_name = name.split("=")[0].strip()
                part_type = (rhs or "").strip().lower()
                part_expr = ""
                idx += 1
                while idx < len(lines):
                    sub = lines[idx]
                    sub_s = sub.strip()
                    if not sub_s:
                        idx += 1
                        continue
                    sub_indent = _indent_level(sub)
                    if sub_indent <= indent:
                        break
                    if sub_s.startswith("source") and "=" in sub_s:
                        _, src_rhs = sub_s.split("=", 1)
                        part_expr, idx = _parse_expression_value(
                            src_rhs, lines, idx + 1, sub_indent
                        )
                        continue
                    idx += 1
                if part_type == "m" or "let" in part_expr.lower():
                    power_query[f"{table_name}::{part_name}"] = redact_m_secrets(part_expr)
                pending_desc = None
                continue

        pending_desc = None
        idx += 1

    return (
        TableIR(
            name=table_name,
            is_hidden=table_hidden if table_hidden is not None else False,
            columns=sorted(columns, key=lambda c: c.name),
        ),
        sorted(measures, key=lambda m: (m.table_name, m.name)),
        power_query,
    )


def _normalize_tmdl_cardinality(from_card: str | None, to_card: str | None) -> str | None:
    if not from_card and not to_card:
        return None
    mapping = {"one": "1", "many": "*"}
    left = mapping.get((from_card or "many").lower(), from_card or "?")
    right = mapping.get((to_card or "one").lower(), to_card or "?")
    return f"{left}:{right}"


def _parse_relationships_tmdl(path: Path) -> list[RelationshipIR]:
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    relationships: list[RelationshipIR] = []
    idx = 0
    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        if not stripped.startswith("relationship "):
            idx += 1
            continue
        indent = _indent_level(raw)
        props: dict[str, str] = {}
        idx += 1
        while idx < len(lines):
            sub = lines[idx]
            sub_s = sub.strip()
            if not sub_s:
                idx += 1
                continue
            if _indent_level(sub) <= indent:
                break
            prop = _PROP_RE.match(sub_s)
            if prop:
                props[prop.group(1)] = prop.group(2).strip()
            idx += 1

        from_table, from_col = _split_table_column(props.get("fromColumn", ""))
        to_table, to_col = _split_table_column(props.get("toColumn", ""))
        if not (from_table and from_col and to_table and to_col):
            continue
        is_active = _parse_bool(props.get("isActive"))
        relationships.append(
            RelationshipIR(
                from_table=from_table,
                from_column=from_col,
                to_table=to_table,
                to_column=to_col,
                is_active=True if is_active is None else is_active,
                cardinality=_normalize_tmdl_cardinality(
                    props.get("fromCardinality"), props.get("toCardinality")
                ),
                cross_filtering=props.get("crossFilteringBehavior", "oneDirection"),
                rely_on_referential_integrity=bool(
                    _parse_bool(props.get("relyOnReferentialIntegrity"))
                ),
            )
        )
    relationships.sort(key=lambda r: (r.from_table, r.from_column, r.to_table, r.to_column))
    return relationships


def _parse_expressions_tmdl(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    expressions: dict[str, str] = {}
    idx = 0
    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        match = _HEADER_RE.match(stripped)
        if not match or match.group(1) != "expression":
            idx += 1
            continue
        indent = _indent_level(raw)
        name = _unquote_tmdl(match.group(2))
        rhs = match.group(3)
        body, idx = _parse_expression_value(rhs, lines, idx + 1, indent)
        if name:
            expressions[f"expression::{name}"] = redact_m_secrets(body)
    return expressions


def parse_pbip(path: Path) -> ModelIR:
    """Parse a .pbip project or TMDL semantic-model directory into a ModelIR."""
    def_dir = _resolve_definition_dir(path)
    tables_dir = def_dir / "tables"

    tables: list[TableIR] = []
    measures: list[MeasureIR] = []
    power_query: dict[str, str] = {}
    total_bytes = 0

    if tables_dir.is_dir():
        for tmdl_file in sorted(tables_dir.glob("*.tmdl")):
            if tmdl_file.is_symlink() or not tmdl_file.resolve().is_relative_to(def_dir):
                raise SecurityError(f"Unsafe TMDL path detected: {tmdl_file.name!r}")
            total_bytes += tmdl_file.stat().st_size
            tbl, tbl_measures, tbl_pq = _parse_table_tmdl(tmdl_file)
            tables.append(tbl)
            measures.extend(tbl_measures)
            power_query.update(tbl_pq)

    rel_file = def_dir / "relationships.tmdl"
    if rel_file.is_file():
        if rel_file.is_symlink() or not rel_file.resolve().is_relative_to(def_dir):
            raise SecurityError("Unsafe relationships.tmdl path detected.")
        total_bytes += rel_file.stat().st_size
    relationships = _parse_relationships_tmdl(rel_file)

    expr_file = def_dir / "expressions.tmdl"
    if expr_file.is_file():
        if expr_file.is_symlink() or not expr_file.resolve().is_relative_to(def_dir):
            raise SecurityError("Unsafe expressions.tmdl path detected.")
        total_bytes += expr_file.stat().st_size
        power_query.update(_parse_expressions_tmdl(expr_file))

    tables.sort(key=lambda t: t.name)
    measures.sort(key=lambda m: (m.table_name, m.name))
    power_query = dict(sorted(power_query.items()))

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
        source_format="pbip",
        file_size_bytes=total_bytes,
        tables=tables,
        relationships=relationships,
        measures=measures,
        power_query_expressions=power_query,
        capabilities=capabilities,
        parser_notes=[
            "Parsed from .pbip/TMDL definition folder; VertiPaq storage statistics are "
            "unavailable in source-controlled TMDL projects."
        ],
    )
