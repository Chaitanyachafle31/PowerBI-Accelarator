"""Parser router for Power BI semantic-model files."""

from __future__ import annotations

from pathlib import Path

from modelaudit_core.parsers.pbip import parse_pbip
from modelaudit_core.parsers.pbit import parse_pbit
from modelaudit_core.parsers.pbix import parse_pbix
from modelaudit_core.schemas import ModelIR
from modelaudit_core.security import DEFAULT_ZIP_LIMITS, ZipSafetyLimits


def load_model(
    path: str | Path,
    *,
    zip_limits: ZipSafetyLimits = DEFAULT_ZIP_LIMITS,
) -> ModelIR:
    """Parse a supported Power BI file (.pbix, .pbit, or .pbip/TMDL folder) into a ModelIR."""
    file_path = Path(path)
    if file_path.is_dir():
        return parse_pbip(file_path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Power BI file or directory not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".pbix":
        return parse_pbix(file_path, zip_limits=zip_limits)
    if suffix == ".pbit":
        return parse_pbit(file_path, zip_limits=zip_limits)
    if suffix == ".pbip":
        return parse_pbip(file_path)

    raise ValueError(
        f"Unsupported file extension {suffix!r}. Supported formats: .pbix, .pbit, .pbip/TMDL."
    )


__all__ = ["load_model", "parse_pbip", "parse_pbit", "parse_pbix"]
