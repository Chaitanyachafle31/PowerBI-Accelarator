"""Tests for Phase 3 .pbip/TMDL parser and expanded deterministic BPA rules."""

from __future__ import annotations

import json
from pathlib import Path

from modelaudit_core.parsers import load_model
from modelaudit_core.rules import audit_model
from modelaudit_core.schemas import ColumnIR, ModelIR, RelationshipIR, TableIR


def _create_pbip_project(root: Path) -> Path:
    def_dir = root / "Sales.SemanticModel" / "definition"
    tables_dir = def_dir / "tables"
    tables_dir.mkdir(parents=True)

    manifest = {
        "version": "1.0",
        "artifacts": [{"report": {"path": "Sales.Report"}}],
    }
    pbip_path = root / "Sales.pbip"
    pbip_path.write_text(json.dumps(manifest), encoding="utf-8")

    (tables_dir / "Sales.tmdl").write_text(
        """table Sales
\tcolumn OrderKey
\t\tdataType: double
\t\tisHidden
\tcolumn CustomerKey
\t\tdataType: int64
\t\tisHidden: false
\tcolumn Amount
\t\tdataType: double
\tcolumn Bucket = IF(Sales[Amount] > 100, "High", "Low")
\t\tdataType: string
\t/// Gross revenue before discounts
\tmeasure 'Total Revenue' = SUM(Sales[Amount]) / COUNTROWS(Sales)
\t\tformatString: $#,0.00
\t\tdisplayFolder: KPIs
\tmeasure 'No Format' =
\t\tSUM(Sales[Amount])
\tpartition Sales = m
\t\tsource = ```
\t\t\tlet
\t\t\t    Src = Sql.Database("srv", "db", [Password="TopSecretPw"])
\t\t\tin Src
\t\t\t```
""",
        encoding="utf-8",
    )

    (tables_dir / "Customer.tmdl").write_text(
        """table Customer
\tcolumn CustomerKey
\t\tdataType: int64
\t\tisKey
\tcolumn Name
\t\tdataType: string
""",
        encoding="utf-8",
    )

    (def_dir / "relationships.tmdl").write_text(
        """relationship rel_sales_customer
\tfromColumn: Sales.CustomerKey
\ttoColumn: Customer.CustomerKey
\tfromCardinality: many
\ttoCardinality: one
\tcrossFilteringBehavior: oneDirection
\tisActive: false
""",
        encoding="utf-8",
    )

    (def_dir / "expressions.tmdl").write_text(
        """expression SharedToken =
\tlet ApiKey = "SuperSecretKey" in ApiKey
""",
        encoding="utf-8",
    )
    return pbip_path


def test_pbip_tmdl_parser_and_rules(tmp_path: Path) -> None:
    pbip_path = _create_pbip_project(tmp_path)
    model = load_model(pbip_path)

    assert model.source_format == "pbip"
    assert model.capabilities.has_measure_format_string is True
    assert model.capabilities.has_column_visibility is True
    assert model.capabilities.has_vertipaq_stats is False
    assert [t.name for t in model.tables] == ["Customer", "Sales"]
    assert len(model.relationships) == 1
    assert model.relationships[0].is_active is False

    # Secrets in partition M and shared expressions must be redacted.
    all_m = "\n".join(model.power_query_expressions.values())
    assert "TopSecretPw" not in all_m
    assert "SuperSecretKey" not in all_m
    assert "[REDACTED]" in all_m

    report = audit_model(model)
    rule_ids = {f.rule_id for f in report.findings}
    assert "MODEL_INACTIVE_RELATIONSHIP" in rule_ids
    assert "MODEL_HIDE_FOREIGN_KEYS" in rule_ids
    assert "DAX_DIVIDE_INSTEAD_OF_SLASH" in rule_ids
    assert "FMT_MEASURE_MISSING_FORMAT" in rule_ids
    assert {s.rule_id for s in report.skipped_rules} == {"PERF_HIGH_CARDINALITY_COLUMN"}

    # Total Revenue has formatString so only 'No Format' triggers FMT_MEASURE_MISSING_FORMAT.
    fmt_refs = [f.object_ref for f in report.findings if f.rule_id == "FMT_MEASURE_MISSING_FORMAT"]
    assert fmt_refs == ["'Sales'[No Format]"]


def test_phase3_rules_no_measures_float_key_wide_table() -> None:
    wide_cols = [
        ColumnIR(table_name="Fact", name=f"Col{i}", data_type="Int64") for i in range(55)
    ]
    wide_cols.append(ColumnIR(table_name="Fact", name="JoinKey", data_type="Float64"))

    model = ModelIR(
        source_name="phase3_synth.pbix",
        source_format="pbix",
        file_size_bytes=2048,
        tables=[
            TableIR(name="Fact", columns=wide_cols),
            TableIR(
                name="Dim",
                columns=[ColumnIR(table_name="Dim", name="JoinKey", data_type="Float64")],
            ),
        ],
        relationships=[
            RelationshipIR(
                from_table="Fact",
                from_column="JoinKey",
                to_table="Dim",
                to_column="JoinKey",
                cardinality="M:1",
                cross_filtering="Single",
                is_active=True,
            )
        ],
    )
    report = audit_model(model)
    rule_ids = {f.rule_id for f in report.findings}
    assert "MODEL_NO_MEASURES" in rule_ids
    assert "MODEL_FLOAT_KEY_COLUMN" in rule_ids
    assert "MODEL_WIDE_TABLE" in rule_ids

    float_refs = [f.object_ref for f in report.findings if f.rule_id == "MODEL_FLOAT_KEY_COLUMN"]
    assert float_refs == ["'Dim'[JoinKey]", "'Fact'[JoinKey]"]
