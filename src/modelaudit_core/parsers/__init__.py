"""Parser router for Power BI semantic-model files."""

from __future__ import annotations

from pathlib import Path

from modelaudit_core.parsers.pbit import parse_pbit
from modelaudit_core.parsers.pbix import parse_pbix
from modelaudit_core.schemas import ModelIR


def load_model(path: str | Path) -> ModelIR:
    """Parse a supported Power BI file (.pbix or .pbit) into a normalized ModelIR."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Power BI file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".pbix":
        return parse_pbix(file_path)
    if suffix == ".pbit":
        return parse_pbit(file_path)

    raise ValueError(
        f"Unsupported file extension {suffix!r}. Phase 1 supports .pbix and .pbit files."
    )


__all__ = ["load_model", "parse_pbit", "parse_pbix"]
