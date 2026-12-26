"""First 10 deterministic Power BI best-practice rules (Phase 1)."""

from __future__ import annotations

import re

from modelaudit_core.dax import strip_dax_noise
from modelaudit_core.rules.base import RuleDefinition
from modelaudit_core.schemas import Finding, ModelIR

# Regex patterns evaluated ONLY after strip_dax_noise() removes comments, strings,
# and single-quoted 'Table' names.
_SLASH_DIVISION_RE = re.compile(r"(?<!/)/(?![/*])")
_IFERROR_RE = re.compile(r"\bIFERROR\s*\(", re.IGNORECASE)
_CALCULATE_RE = re.compile(r"\bCALCULATE(?:TABLE)?\s*\(", re.IGNORECASE)
# Match FILTER(Table, ...), FILTER('Table', ...), FILTER(ALL(Table), ...), or
# FILTER(ALL('Table'), ...) — while excluding column-scoped FILTER(ALL(Table[Col]), ...).
_FILTER_ALL_RE = re.compile(
    r"\bFILTER\s*\(\s*(?:ALL\s*\(\s*(?:''|[A-Za-z_]\w*)\s*\)|(?:''|[A-Za-z_]\w*))\s*,",
    re.IGNORECASE,
)
_AUTO_DATE_PREFIXES = ("LocalDateTable_", "DateTableTemplate_")

# Thresholds for VertiPaq high-cardinality and Phase 3 structural rules.
HIGH_CARDINALITY_THRESHOLD = 100_000
HIGH_CARDINALITY_SIZE_BYTES = 10 * 1024 * 1024  # 10 MiB
WIDE_TABLE_COLUMN_THRESHOLD = 50
_FLOAT_TYPE_TOKENS = {"double", "float", "float32", "float64", "single"}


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


def _has_filter_over_table_in_calculate(cleaned_dax: str) -> bool:
    """Detect `CALCULATE(..., FILTER(<table or ALL(table)>, ...))` with balanced parentheses."""
    for match in _CALCULATE_RE.finditer(cleaned_dax):
        depth = 1
        pos = match.end()
        start = pos
        while pos < len(cleaned_dax) and depth > 0:
            ch = cleaned_dax[pos]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            pos += 1
        body = cleaned_dax[start : pos - 1]
        if _FILTER_ALL_RE.search(body):
            return True
    return False


# ---------------------------------------------------------------------------
# Guard functions (skip cleanly when parser does not expose required metadata)
# ---------------------------------------------------------------------------


def _require_column_visibility(model: ModelIR) -> str | None:
    if not model.capabilities.has_column_visibility:
        return (
            f"Parser for .{model.source_format} did not expose column visibility (IsHidden); "
            "skipped to avoid false positives."
        )
    return None


def _require_measure_format_string(model: ModelIR) -> str | None:
    if not model.capabilities.has_measure_format_string:
        return (
            f"Parser for .{model.source_format} did not expose measure FormatString; "
            "skipped to avoid false positives."
        )
    return None


def _require_vertipaq_stats(model: ModelIR) -> str | None:
    if not model.capabilities.has_vertipaq_stats:
        return (
            f"VertiPaq column statistics are unavailable for .{model.source_format} files."
        )
    return None


# ---------------------------------------------------------------------------
# Rule implementations
# ---------------------------------------------------------------------------


def _check_bidirectional(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["REL_BIDIRECTIONAL_FILTER"]
    findings: list[Finding] = []
    for rel in model.relationships:
        if _is_bidirectional(rel.cross_filtering):
            ref = f"{rel.from_table}[{rel.from_column}] <-> {rel.to_table}[{rel.to_column}]"
            findings.append(
                rule.make_finding(
                    object_type="relationship",
                    object_ref=ref,
                    message=(
                        f"Relationship uses bi-directional cross-filtering "
                        f"({rel.cross_filtering}, active={rel.is_active})."
                    ),
                    evidence={
                        "cross_filtering": rel.cross_filtering,
                        "cardinality": rel.cardinality,
                        "is_active": rel.is_active,
                    },
                )
            )
    return findings


def _check_many_to_many(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["REL_MANY_TO_MANY"]
    findings: list[Finding] = []
    for rel in model.relationships:
        if _is_many_to_many(rel.cardinality):
            ref = f"{rel.from_table}[{rel.from_column}] *:* {rel.to_table}[{rel.to_column}]"
            findings.append(
                rule.make_finding(
                    object_type="relationship",
                    object_ref=ref,
                    message=f"Relationship uses many-to-many cardinality ({rel.cardinality}).",
                    evidence={
                        "cardinality": rel.cardinality,
                        "cross_filtering": rel.cross_filtering,
                        "is_active": rel.is_active,
                    },
                )
            )
    return findings


def _check_auto_date_time(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_AUTO_DATE_TIME"]
    auto_tables = sorted(t.name for t in model.tables if _is_auto_date_table(t.name))
    if not auto_tables:
        return []
    return [
        rule.make_finding(
            object_type="model",
            object_ref=model.source_name,
            message=(
                f"Detected {len(auto_tables)} auto-generated date table(s), indicating "
                "Power BI Auto Date/Time is enabled."
            ),
            evidence={"auto_date_table_count": len(auto_tables), "tables": auto_tables[:20]},
        )
    ]


def _check_hide_foreign_keys(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_HIDE_FOREIGN_KEYS"]
    col_map = model.column_map
    findings: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for rel in model.relationships:
        key = (rel.from_table, rel.from_column)
        if key in seen or _is_auto_date_table(rel.from_table) or _is_auto_date_table(rel.to_table):
            continue
        col = col_map.get(key)
        if col is not None and col.is_hidden is False:
            seen.add(key)
            findings.append(
                rule.make_finding(
                    object_type="column",
                    object_ref=f"'{rel.from_table}'[{rel.from_column}]",
                    message=(
                        f"Foreign-key column '{rel.from_table}'[{rel.from_column}] "
                        f"(related to '{rel.to_table}'[{rel.to_column}]) is visible "
                        "to report authors."
                    ),
                    evidence={
                        "to_table": rel.to_table,
                        "to_column": rel.to_column,
                        "data_type": col.data_type,
                    },
                )
            )
    return findings


def _check_disconnected_tables(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_DISCONNECTED_TABLE"]
    connected: set[str] = set()
    for rel in model.relationships:
        connected.add(rel.from_table)
        connected.add(rel.to_table)

    findings: list[Finding] = []
    for table in model.tables:
        if _is_auto_date_table(table.name):
            continue
        # Dedicated measures tables typically have no columns or one hidden dummy column.
        non_hidden_cols = [c for c in table.columns if c.is_hidden is not True]
        has_measures = any(m.table_name == table.name for m in model.measures)
        is_measures_only = has_measures and len(table.columns) <= 1 and len(non_hidden_cols) == 0
        if table.name not in connected and not is_measures_only:
            findings.append(
                rule.make_finding(
                    object_type="table",
                    object_ref=table.name,
                    message=f"Table '{table.name}' has no relationships to any other table.",
                    evidence={
                        "column_count": len(table.columns),
                        "measure_count": sum(
                            1 for m in model.measures if m.table_name == table.name
                        ),
                        "row_count": table.row_count,
                    },
                )
            )
    return findings


def _check_divide_operator(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["DAX_DIVIDE_INSTEAD_OF_SLASH"]
    findings: list[Finding] = []
    for msr in model.measures:
        cleaned = strip_dax_noise(msr.expression)
        matches = _SLASH_DIVISION_RE.findall(cleaned)
        if matches:
            findings.append(
                rule.make_finding(
                    object_type="measure",
                    object_ref=f"'{msr.table_name}'[{msr.name}]",
                    message=(
                        f"Measure uses the `/` operator ({len(matches)} occurrence(s)) "
                        "instead of DIVIDE()."
                    ),
                    evidence={"occurrence_count": len(matches)},
                )
            )
    return findings


def _check_avoid_iferror(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["DAX_AVOID_IFERROR"]
    findings: list[Finding] = []
    for msr in model.measures:
        cleaned = strip_dax_noise(msr.expression)
        matches = _IFERROR_RE.findall(cleaned)
        if matches:
            findings.append(
                rule.make_finding(
                    object_type="measure",
                    object_ref=f"'{msr.table_name}'[{msr.name}]",
                    message=(
                        f"Measure calls IFERROR() ({len(matches)} occurrence(s)), "
                        "which forces row-by-row evaluation and hides bugs."
                    ),
                    evidence={"occurrence_count": len(matches)},
                )
            )
    return findings


def _check_filter_table_in_calculate(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["DAX_FILTER_TABLE_IN_CALCULATE"]
    findings: list[Finding] = []
    for msr in model.measures:
        cleaned = strip_dax_noise(msr.expression)
        if _has_filter_over_table_in_calculate(cleaned):
            findings.append(
                rule.make_finding(
                    object_type="measure",
                    object_ref=f"'{msr.table_name}'[{msr.name}]",
                    message=(
                        "Measure appears to pass FILTER() over a table expression inside "
                        "CALCULATE()/CALCULATETABLE(), which may materialize unnecessary rows."
                    ),
                    evidence={},
                )
            )
    return findings


def _check_measure_missing_format(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["FMT_MEASURE_MISSING_FORMAT"]
    findings: list[Finding] = []
    for msr in model.measures:
        if not msr.format_string or not msr.format_string.strip():
            findings.append(
                rule.make_finding(
                    object_type="measure",
                    object_ref=f"'{msr.table_name}'[{msr.name}]",
                    message=f"Measure '{msr.name}' has no format string defined.",
                    evidence={"display_folder": msr.display_folder},
                )
            )
    return findings


def _check_high_cardinality_columns(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["PERF_HIGH_CARDINALITY_COLUMN"]
    findings: list[Finding] = []
    for table in model.tables:
        if _is_auto_date_table(table.name):
            continue
        for col in table.columns:
            if col.cardinality is None:
                continue
            total_bytes = col.total_bytes
            if (
                col.cardinality >= HIGH_CARDINALITY_THRESHOLD
                or total_bytes >= HIGH_CARDINALITY_SIZE_BYTES
            ):
                findings.append(
                    rule.make_finding(
                        object_type="column",
                        object_ref=f"'{table.name}'[{col.name}]",
                        message=(
                            f"Column has high cardinality ({col.cardinality:,}) or storage size "
                            f"({total_bytes / (1024 * 1024):.2f} MiB)."
                        ),
                        evidence={
                            "cardinality": col.cardinality,
                            "dictionary_bytes": col.dictionary_bytes,
                            "hash_index_bytes": col.hash_index_bytes,
                            "data_size_bytes": col.data_size_bytes,
                            "total_bytes": total_bytes,
                            "data_type": col.data_type,
                        },
                    )
                )
    return findings


def _check_inactive_relationships(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_INACTIVE_RELATIONSHIP"]
    findings: list[Finding] = []
    for rel in model.relationships:
        if not rel.is_active:
            ref = f"{rel.from_table}[{rel.from_column}] -> {rel.to_table}[{rel.to_column}]"
            findings.append(
                rule.make_finding(
                    object_type="relationship",
                    object_ref=ref,
                    message=(
                        "Relationship is inactive; verify it is intentionally used via "
                        "USERELATIONSHIP() and not a forgotten join."
                    ),
                    evidence={
                        "cardinality": rel.cardinality,
                        "cross_filtering": rel.cross_filtering,
                    },
                )
            )
    return findings


def _check_no_measures(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_NO_MEASURES"]
    if model.measures:
        return []
    return [
        rule.make_finding(
            object_type="model",
            object_ref=model.source_name,
            message=(
                "Semantic model defines 0 explicit DAX measures, indicating reliance on "
                "implicit column summarization."
            ),
            evidence={"table_count": len(model.tables)},
        )
    ]


def _check_float_key_columns(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_FLOAT_KEY_COLUMN"]
    col_map = model.column_map
    findings: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for rel in model.relationships:
        if _is_auto_date_table(rel.from_table) or _is_auto_date_table(rel.to_table):
            continue
        for key in ((rel.from_table, rel.from_column), (rel.to_table, rel.to_column)):
            if key in seen:
                continue
            col = col_map.get(key)
            if col is None or not col.data_type:
                continue
            if col.data_type.strip().lower() in _FLOAT_TYPE_TOKENS:
                seen.add(key)
                findings.append(
                    rule.make_finding(
                        object_type="column",
                        object_ref=f"'{key[0]}'[{key[1]}]",
                        message=(
                            f"Relationship key column uses floating-point type "
                            f"({col.data_type!r}), risking precision mismatches and slower joins."
                        ),
                        evidence={"data_type": col.data_type},
                    )
                )
    return findings


def _check_wide_tables(model: ModelIR) -> list[Finding]:
    rule = RULE_MAP["MODEL_WIDE_TABLE"]
    findings: list[Finding] = []
    for table in model.tables:
        if _is_auto_date_table(table.name):
            continue
        if len(table.columns) > WIDE_TABLE_COLUMN_THRESHOLD:
            findings.append(
                rule.make_finding(
                    object_type="table",
                    object_ref=table.name,
                    message=(
                        f"Table '{table.name}' has {len(table.columns)} columns "
                        f"(threshold: {WIDE_TABLE_COLUMN_THRESHOLD})."
                    ),
                    evidence={
                        "column_count": len(table.columns),
                        "threshold": WIDE_TABLE_COLUMN_THRESHOLD,
                    },
                )
            )
    return findings


ALL_RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition(
        rule_id="REL_BIDIRECTIONAL_FILTER",
        name="Avoid bi-directional cross-filtering",
        category="Modeling",
        severity=2,
        description=(
            "Bi-directional relationships can introduce filter ambiguity, unexpected totals, "
            "and slower VertiPaq queries."
        ),
        recommendation=(
            "Set cross-filtering to single direction and use CROSSFILTER() selectively inside "
            "specific measures if required."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_bidirectional,
    ),
    RuleDefinition(
        rule_id="REL_MANY_TO_MANY",
        name="Avoid many-to-many relationships",
        category="Modeling",
        severity=2,
        description=(
            "Direct many-to-many relationships bypass referential integrity checks and can "
            "cause ambiguous or inflated aggregations."
        ),
        recommendation=(
            "Introduce a dedicated conformed dimension or bridge table using 1:* relationships "
            "with single-direction filtering."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_many_to_many,
    ),
    RuleDefinition(
        rule_id="MODEL_AUTO_DATE_TIME",
        name="Disable Auto Date/Time",
        category="Performance",
        severity=2,
        description=(
            "Power BI's Auto Date/Time creates hidden LocalDateTable_* tables for every date "
            "column, bloating model size and refresh times."
        ),
        recommendation=(
            "Disable Auto Date/Time in Power BI Desktop options and mark a single conformed "
            "Calendar/Date dimension table."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_auto_date_time,
    ),
    RuleDefinition(
        rule_id="MODEL_HIDE_FOREIGN_KEYS",
        name="Hide foreign-key columns",
        category="Modeling",
        severity=1,
        description=(
            "Visible foreign-key columns on the many side of a relationship confuse report "
            "authors and can break cross-filtering when dragged into visuals."
        ),
        recommendation=(
            "Hide the foreign-key column on the fact/child table and expose the descriptive "
            "attributes from the related dimension table."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_hide_foreign_keys,
        availability_guard=_require_column_visibility,
    ),
    RuleDefinition(
        rule_id="MODEL_DISCONNECTED_TABLE",
        name="Review disconnected tables",
        category="Modeling",
        severity=1,
        description=(
            "Tables with no relationships may be unused leftovers, broken joins, or "
            "intentional parameter/slicer tables that should be documented."
        ),
        recommendation=(
            "Connect the table into the star schema if it participates in filtering, hide "
            "measures-only tables' dummy columns, or remove unused staging tables."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_disconnected_tables,
    ),
    RuleDefinition(
        rule_id="DAX_DIVIDE_INSTEAD_OF_SLASH",
        name="Use DIVIDE() instead of `/` operator",
        category="DAX",
        severity=1,
        description=(
            "Raw `/` division raises division-by-zero errors or requires verbose IF guards "
            "compared to DIVIDE()."
        ),
        recommendation=(
            "Replace `numerator / denominator` with `DIVIDE(numerator, denominator)` (or "
            "supply an explicit alternate result)."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_divide_operator,
    ),
    RuleDefinition(
        rule_id="DAX_AVOID_IFERROR",
        name="Avoid IFERROR() in DAX",
        category="DAX",
        severity=2,
        description=(
            "IFERROR() can disable Formula Engine optimizations, degrade query performance, "
            "and mask genuine data or logic errors."
        ),
        recommendation=(
            "Use DIVIDE() for division-by-zero protection or explicit IF()/ISBLANK()/ISERROR() "
            "guards on targeted expressions."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_avoid_iferror,
    ),
    RuleDefinition(
        rule_id="DAX_FILTER_TABLE_IN_CALCULATE",
        name="Avoid FILTER() over full table inside CALCULATE",
        category="Performance",
        severity=3,
        description=(
            "Passing FILTER(Table, ...) or FILTER(ALL(Table), ...) into CALCULATE iterates "
            "over the entire table instead of pushing simple column predicates."
        ),
        recommendation=(
            "Replace simple table filters with direct boolean column predicates or "
            "FILTER(ALL('Table'[Column]), ...) on the specific column."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_filter_table_in_calculate,
    ),
    RuleDefinition(
        rule_id="FMT_MEASURE_MISSING_FORMAT",
        name="Assign format strings to measures",
        category="Formatting",
        severity=1,
        description=(
            "Measures without explicit format strings render inconsistently across visuals "
            "and exports."
        ),
        recommendation=(
            "Set an explicit FormatString (e.g., `#,0`, `$#,0.00`, `0.0%`) on every "
            "visible measure."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_measure_missing_format,
        availability_guard=_require_measure_format_string,
    ),
    RuleDefinition(
        rule_id="PERF_HIGH_CARDINALITY_COLUMN",
        name="Optimize high-cardinality or large columns",
        category="Performance",
        severity=3,
        description=(
            "Columns with very high distinct counts or large VertiPaq footprint drive memory "
            "pressure, slow compression, and increase refresh duration."
        ),
        recommendation=(
            "Remove unused surrogate keys/timestamps, split datetime into separate date and time "
            "columns, reduce numeric precision, or round/bin where appropriate."
        ),
        applicable_formats=("pbix",),
        check=_check_high_cardinality_columns,
        availability_guard=_require_vertipaq_stats,
    ),
    RuleDefinition(
        rule_id="MODEL_INACTIVE_RELATIONSHIP",
        name="Review inactive relationships",
        category="Modeling",
        severity=0,
        description=(
            "Inactive relationships do not propagate filters unless explicitly invoked with "
            "USERELATIONSHIP()."
        ),
        recommendation=(
            "Confirm the inactive relationship supports role-playing dimensions via "
            "USERELATIONSHIP(), or remove it if obsolete."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_inactive_relationships,
    ),
    RuleDefinition(
        rule_id="MODEL_NO_MEASURES",
        name="Define explicit DAX measures",
        category="Modeling",
        severity=1,
        description=(
            "Models without explicit measures rely on implicit visual aggregations, "
            "which are harder to audit, reuse, and format consistently."
        ),
        recommendation=(
            "Create explicit DAX measures for core KPIs and hide raw numeric columns "
            "that should not be implicitly summarized."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_no_measures,
    ),
    RuleDefinition(
        rule_id="MODEL_FLOAT_KEY_COLUMN",
        name="Avoid floating-point relationship keys",
        category="Performance",
        severity=2,
        description=(
            "Floating-point join keys (double/float) can cause rounding mismatches and "
            "suboptimal VertiPaq compression compared to integer keys."
        ),
        recommendation=(
            "Convert relationship key columns to whole integer (Int64) or exact text keys "
            "upstream in Power Query or the data warehouse."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_float_key_columns,
    ),
    RuleDefinition(
        rule_id="MODEL_WIDE_TABLE",
        name="Normalize or prune wide tables",
        category="Performance",
        severity=1,
        description=(
            "Very wide tables increase memory footprint, slow refreshes, and clutter the "
            "field list for report authors."
        ),
        recommendation=(
            "Drop unused columns upstream and normalize repeating attributes into focused "
            "dimension tables."
        ),
        applicable_formats=("pbix", "pbit", "pbip"),
        check=_check_wide_tables,
    ),
)

RULE_MAP: dict[str, RuleDefinition] = {rule.rule_id: rule for rule in ALL_RULES}
