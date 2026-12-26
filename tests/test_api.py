"""Integration and security tests for the Phase 2 FastAPI service."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from modelaudit_api.app import app, create_app
from modelaudit_api.exports import safe_download_stem

FIXTURE_PBIX = Path(__file__).parent / "fixtures" / "Artificial_Intelligence_Sample.pbix"


def _build_synthetic_pbit_bytes() -> bytes:
    schema = {
        "model": {
            "tables": [
                {
                    "name": "Sales",
                    "columns": [
                        {"name": "SalesKey", "dataType": "int64", "isHidden": True},
                        {"name": "Amount", "dataType": "double", "isHidden": False},
                        {"name": "ProductKey", "dataType": "int64", "isHidden": False},
                    ],
                    "measures": [
                        {
                            "name": "Avg Price",
                            "expression": "SUM(Sales[Amount]) / COUNTROWS(Sales)",
                            "formatString": "",
                        }
                    ],
                },
                {
                    "name": "Product",
                    "columns": [
                        {"name": "ProductKey", "dataType": "int64", "isHidden": False},
                    ],
                },
            ],
            "relationships": [
                {
                    "fromTable": "Sales",
                    "fromColumn": "ProductKey",
                    "toTable": "Product",
                    "toColumn": "ProductKey",
                    "crossFilteringBehavior": "bothDirections",
                    "isActive": True,
                }
            ],
        }
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
    return buf.getvalue()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert set(body["supported_formats"]) == {"pbix", "pbit"}
    assert body["max_upload_bytes"] == 500 * 1024 * 1024
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["cache-control"] == "no-store"


def test_rules_catalog_endpoint(client: TestClient) -> None:
    resp = client.get("/api/rules")
    assert resp.status_code == 200
    rules = resp.json()
    assert len(rules) == 14
    rule_ids = {r["rule_id"] for r in rules}
    assert "DAX_FILTER_TABLE_IN_CALCULATE" in rule_ids
    assert "PERF_HIGH_CARDINALITY_COLUMN" in rule_ids
    assert "MODEL_NO_MEASURES" in rule_ids
    assert "MODEL_FLOAT_KEY_COLUMN" in rule_ids


@pytest.mark.skipif(not FIXTURE_PBIX.is_file(), reason="PBIX fixture missing")
def test_audit_pbix_fixture(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))

    with FIXTURE_PBIX.open("rb") as fh:
        resp = client.post(
            "/api/audit",
            files={"file": ("Artificial_Intelligence_Sample.pbix", fh, "application/octet-stream")},
        )

    assert resp.status_code == 200
    data = resp.json()
    report = data["report"]
    graph = data["graph"]

    assert report["source_name"] == "Artificial_Intelligence_Sample.pbix"
    assert report["source_format"] == "pbix"
    assert report["score"]["overall_score"] == 56
    assert report["score"]["grade"] == "D"
    assert report["score"]["finding_count"] == 20

    assert len(graph["nodes"]) == 12
    assert len(graph["edges"]) == 12
    disconnected = sorted(n["name"] for n in graph["nodes"] if n["is_disconnected"])
    assert disconnected == ["Opportunity Forecast Adjustment", "Territories"]

    assert len(data["top_columns"]) > 0
    assert data["processing_ms"] >= 0
    assert resp.headers["cache-control"] == "no-store"
    assert list(tmp_path.glob("modelaudit_*")) == []


def test_audit_synthetic_pbit(client: TestClient) -> None:
    pbit_bytes = _build_synthetic_pbit_bytes()
    resp = client.post(
        "/api/audit",
        files={"file": ("demo.pbit", io.BytesIO(pbit_bytes), "application/octet-stream")},
    )
    assert resp.status_code == 200
    data = resp.json()
    report = data["report"]
    assert report["source_format"] == "pbit"
    skipped_ids = {s["rule_id"] for s in report["skipped_rules"]}
    assert "PERF_HIGH_CARDINALITY_COLUMN" in skipped_ids
    assert data["top_columns"] == []
    assert any(e["is_bidirectional"] for e in data["graph"]["edges"])


def test_audit_rejects_unsupported_extension(client: TestClient) -> None:
    resp = client.post(
        "/api/audit",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert resp.status_code == 415


def test_audit_rejects_empty_upload(client: TestClient) -> None:
    resp = client.post(
        "/api/audit",
        files={"file": ("empty.pbix", io.BytesIO(b""), "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_audit_rejects_corrupt_zip(client: TestClient) -> None:
    resp = client.post(
        "/api/audit",
        files={"file": ("bad.pbix", io.BytesIO(b"not a zip archive"), "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_audit_sanitizes_path_traversal_filename(client: TestClient) -> None:
    pbit_bytes = _build_synthetic_pbit_bytes()
    resp = client.post(
        "/api/audit",
        files={
            "file": (
                "../../secret/demo.pbit",
                io.BytesIO(pbit_bytes),
                "application/octet-stream",
            )
        },
    )
    assert resp.status_code == 200
    assert resp.json()["report"]["source_name"] == "demo.pbit"


def test_audit_enforces_max_upload_size() -> None:
    tiny_app = create_app(max_upload_bytes=16)
    tiny_client = TestClient(tiny_app)
    resp = tiny_client.post(
        "/api/audit",
        files={"file": ("big.pbit", io.BytesIO(b"x" * 32), "application/octet-stream")},
    )
    assert resp.status_code == 413


def test_export_csv_and_markdown(client: TestClient) -> None:
    pbit_bytes = _build_synthetic_pbit_bytes()
    audit_resp = client.post(
        "/api/audit",
        files={"file": ("demo.pbit", io.BytesIO(pbit_bytes), "application/octet-stream")},
    )
    assert audit_resp.status_code == 200
    report = audit_resp.json()["report"]

    # Inject a formula-like prefix to verify CSV neutralization.
    report["findings"][0]["message"] = "=SUM(A1:A2)"

    csv_resp = client.post("/api/export/csv", json=report)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "'=SUM(A1:A2)" in csv_resp.text
    assert 'filename="demo.findings.csv"' in csv_resp.headers["content-disposition"]

    md_resp = client.post("/api/export/markdown", json=report)
    assert md_resp.status_code == 200
    assert "# ModelAudit Report — demo.pbit" in md_resp.text
    assert "## Category Scores" in md_resp.text

    json_resp = client.post("/api/export/json", json=report)
    assert json_resp.status_code == 200
    assert json_resp.json()["source_name"] == "demo.pbit"


def test_safe_download_stem() -> None:
    assert safe_download_stem("../../my model (v2).pbix") == "my_model_v2"
    assert safe_download_stem("...") == "modelaudit_report"


def test_graph_ignores_auto_date_edges_for_role_classification() -> None:
    from modelaudit_api.graph import build_model_graph
    from modelaudit_core.rules import audit_model
    from modelaudit_core.schemas import ColumnIR, ModelIR, RelationshipIR, TableIR

    model = ModelIR(
        source_name="auto_date_roles.pbix",
        source_format="pbix",
        file_size_bytes=1024,
        tables=[
            TableIR(
                name="transactions",
                columns=[
                    ColumnIR(table_name="transactions", name="customer_id", data_type="Int64"),
                    ColumnIR(table_name="transactions", name="txn_dt", data_type="datetime64[ns]"),
                ],
            ),
            TableIR(
                name="customers",
                columns=[
                    ColumnIR(table_name="customers", name="customer_id", data_type="Int64"),
                    ColumnIR(table_name="customers", name="created_at", data_type="datetime64[ns]"),
                    ColumnIR(table_name="customers", name="updated_at", data_type="datetime64[ns]"),
                ],
            ),
            TableIR(
                name="LocalDateTable_1",
                is_hidden=True,
                columns=[ColumnIR(table_name="LocalDateTable_1", name="Date", is_hidden=True)],
            ),
            TableIR(
                name="LocalDateTable_2",
                is_hidden=True,
                columns=[ColumnIR(table_name="LocalDateTable_2", name="Date", is_hidden=True)],
            ),
        ],
        relationships=[
            RelationshipIR(
                from_table="transactions",
                from_column="customer_id",
                to_table="customers",
                to_column="customer_id",
                cardinality="M:1",
                cross_filtering="Single",
            ),
            RelationshipIR(
                from_table="customers",
                from_column="created_at",
                to_table="LocalDateTable_1",
                to_column="Date",
                cardinality="M:1",
                cross_filtering="Single",
            ),
            RelationshipIR(
                from_table="customers",
                from_column="updated_at",
                to_table="LocalDateTable_2",
                to_column="Date",
                cardinality="M:1",
                cross_filtering="Single",
            ),
        ],
    )
    graph = build_model_graph(model, audit_model(model))
    roles = {n.name: n.role for n in graph.nodes}
    assert roles["transactions"] == "fact"
    assert roles["customers"] == "dimension"
    assert roles["LocalDateTable_1"] == "auto_date"
