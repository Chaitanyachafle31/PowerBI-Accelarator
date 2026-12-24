"""Synthetic .pbit tests covering UTF-16-LE decoding and all 10 Phase-1 rules."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from modelaudit_core.parsers import load_model
from modelaudit_core.rules import audit_model
from modelaudit_core.schemas import (
    ColumnIR,
    MetadataCapabilities,
    ModelIR,
    TableIR,
)


def _create_pbit(
    path: Path,
    schema: dict,
    *,
    encoding: str = "utf-16-le",
    with_bom: bool = False,
) -> Path:
    raw = json.dumps(schema).encode(encoding)
    if with_bom and encoding == "utf-16-le":
        raw = b"\xff\xfe" + raw
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("DataModelSchema", raw)
    return path


def _sample_dirty_schema() -> dict:
    return {
        "model": {
            "tables": [
                {
                    "name": "Sales",
                    "columns": [
                        {"name": "SalesKey", "dataType": "int64", "isHidden": True},
                        {"name": "CustomerKey", "dataType": "int64", "isHidden": False},
                        {"name": "Amount", "dataType": "double", "isHidden": False},
                    ],
                    "measures": [
                        {
                            "name": "Gross Margin",
                            "expression": ["SUM(Sales[Amount]) / COUNTROWS(Sales)"],
                            "formatString": "",
                        },
                        {
                            "name": "Safe Ratio With Noise",
                            "expression": (
                                '// Comment with a / b and IFERROR(1,0)\n'
                                'CALCULATE(IF(ISBLANK([Gross Margin]), "N/A", '
                                "DIVIDE(SUM('Cost/Unit'[Amt]), 2)), "
                                "FILTER(ALL('Sales'[Amount]), 'Sales'[Amount] > 0))"
                            ),
                            "formatString": "0.0%",
                        },
                        {
                            "name": "Risky Error Mask",
                            "expression": "IFERROR(SUM(Sales[Amount]), 0)",
                            "formatString": "$#,0",
                        },
                        {
                            "name": "Slow Filter",
                            "expression": (
                                "CALCULATE(SUM(Sales[Amount]), "
                                "FILTER(ALL('Sales'), Sales[Amount] > 100))"
                            ),
                            "formatString": "$#,0",
                        },
                    ],
                    "partitions": [
                        {
                            "name": "SalesPart",
                            "source": {
                                "type": "m",
                                "expression": 'let p = [Password="TopSecret"] in p',
                            },
                        }
                    ],
                },
                {
                    "name": "Customer",
                    "columns": [
                        {"name": "CustomerKey", "dataType": "int64", "isHidden": True},
                        {"name": "Name", "dataType": "string", "isHidden": False},
                    ],
                },
                {
                    "name": "Tags",
                    "columns": [{"name": "CustomerKey", "dataType": "int64", "isHidden": True}],
                },
                {
                    "name": "OrphanTable",
                    "columns": [{"name": "ColA", "dataType": "string", "isHidden": False}],
                },
                {
                    "name": "LocalDateTable_12345",
                    "isHidden": True,
                    "columns": [{"name": "Date", "dataType": "dateTime", "isHidden": True}],
                },
                {
                    "name": "_Measures",
                    "isHidden": False,
                    "columns": [{"name": "Dummy", "dataType": "string", "isHidden": True}],
                    "measures": [
                        {
                            "name": "Total Amount",
                            "expression": "SUM(Sales[Amount])",
                            "formatString": "#,0",
                        }
                    ],
                },
            ],
            "relationships": [
                {
                    "fromTable": "Sales",
                    "fromColumn": "CustomerKey",
                    "toTable": "Customer",
                    "toColumn": "CustomerKey",
                    "crossFilteringBehavior": "bothDirections",
                    # Omitted isActive should default to True.
                },
                {
                    "fromTable": "Tags",
                    "fromColumn": "CustomerKey",
                    "toTable": "Customer",
                    "toColumn": "CustomerKey",
                    "fromCardinality": "many",
                    "toCardinality": "many",
                    "isActive": False,
                },
            ],
        }
    }


def test_pbit_utf16_le_without_and_with_bom(tmp_path: Path) -> None:
    dir_a = tmp_path / "no_bom"
    dir_b = tmp_path / "with_bom"
    dir_a.mkdir()
    dir_b.mkdir()
    p1 = _create_pbit(dir_a / "sample.pbit", _sample_dirty_schema(), with_bom=False)
    p2 = _create_pbit(dir_b / "sample.pbit", _sample_dirty_schema(), with_bom=True)

    m1 = load_model(p1)
    m2 = load_model(p2)
    assert m1.source_format == "pbit"
    assert m1.relationships[0].is_active is True
    assert m1.relationships[1].is_active is False
    assert "TopSecret" not in next(iter(m1.power_query_expressions.values()))

    r1 = audit_model(m1)
    r2 = audit_model(m2)
    assert r1.score == r2.score
    assert r1.findings == r2.findings


def test_all_applicable_rules_fire_without_false_positives(tmp_path: Path) -> None:
    p = _create_pbit(tmp_path / "dirty.pbit", _sample_dirty_schema())
    report = audit_model(load_model(p))

    rule_ids = {f.rule_id for f in report.findings}
    expected = {
        "REL_BIDIRECTIONAL_FILTER",
        "REL_MANY_TO_MANY",
        "MODEL_AUTO_DATE_TIME",
        "MODEL_HIDE_FOREIGN_KEYS",
        "MODEL_DISCONNECTED_TABLE",
        "DAX_DIVIDE_INSTEAD_OF_SLASH",
        "DAX_AVOID_IFERROR",
        "DAX_FILTER_TABLE_IN_CALCULATE",
        "FMT_MEASURE_MISSING_FORMAT",
    }
    assert expected.issubset(rule_ids)

    # VertiPaq rule must be cleanly skipped for .pbit.
    assert {s.rule_id for s in report.skipped_rules} == {"PERF_HIGH_CARDINALITY_COLUMN"}

    # Ensure noise inside comments, strings, and table names did NOT trigger rules.
    assert not any("Safe Ratio With Noise" in f.object_ref for f in report.findings)
    # Dedicated measures-only table should NOT be flagged as disconnected.
    assert not any(
        f.rule_id == "MODEL_DISCONNECTED_TABLE" and f.object_ref == "_Measures"
        for f in report.findings
    )
    # Only OrphanTable should be flagged as disconnected (LocalDateTable_* excluded).
    disconnected = [
        f.object_ref for f in report.findings if f.rule_id == "MODEL_DISCONNECTED_TABLE"
    ]
    assert disconnected == ["OrphanTable"]


def test_high_cardinality_rule_and_capability_guards() -> None:
    model = ModelIR(
        source_name="synth.pbix",
        source_format="pbix",
        file_size_bytes=1234,
        tables=[
            TableIR(
                name="Fact",
                columns=[
                    ColumnIR(
                        table_name="Fact",
                        name="EventId",
                        cardinality=250_000,
                        dictionary_bytes=4_000_000,
                        hash_index_bytes=1_000_000,
                        data_size_bytes=2_000_000,
                    ),
                    ColumnIR(
                        table_name="Fact",
                        name="Status",
                        cardinality=5,
                        data_size_bytes=1024,
                    ),
                ],
            )
        ],
        capabilities=MetadataCapabilities(
            has_column_visibility=False,
            has_measure_format_string=False,
            has_vertipaq_stats=True,
        ),
    )
    report = audit_model(model)
    high_card = [f for f in report.findings if f.rule_id == "PERF_HIGH_CARDINALITY_COLUMN"]
    assert len(high_card) == 1
    assert high_card[0].object_ref == "'Fact'[EventId]"

    skipped_ids = {s.rule_id for s in report.skipped_rules}
    assert "MODEL_HIDE_FOREIGN_KEYS" in skipped_ids
    assert "FMT_MEASURE_MISSING_FORMAT" in skipped_ids
