"""Integration tests against the attached Artificial_Intelligence_Sample.pbix fixture."""

from __future__ import annotations

from pathlib import Path

from modelaudit_core.cli import main as cli_main
from modelaudit_core.parsers import load_model
from modelaudit_core.rules import audit_model

FIXTURE = Path(__file__).parent / "fixtures" / "Artificial_Intelligence_Sample.pbix"


def test_fixture_parses_metadata_and_capabilities() -> None:
    model = load_model(FIXTURE)
    assert model.source_format == "pbix"
    assert model.source_name == "Artificial_Intelligence_Sample.pbix"
    assert len(model.tables) == 12
    assert sum(len(t.columns) for t in model.tables) == 135
    assert len(model.relationships) == 12
    assert len(model.measures) == 29
    assert model.capabilities.has_vertipaq_stats is True
    assert model.capabilities.has_column_visibility is True
    assert model.capabilities.has_measure_format_string is False


def test_fixture_audit_is_byte_deterministic() -> None:
    r1 = audit_model(load_model(FIXTURE)).model_dump_json(indent=2)
    r2 = audit_model(load_model(FIXTURE)).model_dump_json(indent=2)
    assert r1 == r2


def test_cli_outputs_valid_json_file(tmp_path: Path) -> None:
    out_file = tmp_path / "report.audit.json"
    exit_code = cli_main([str(FIXTURE), "--output", str(out_file)])
    assert exit_code == 0
    content = out_file.read_text(encoding="utf-8")
    assert '"overall_score"' in content
    assert '"Artificial_Intelligence_Sample.pbix"' in content
