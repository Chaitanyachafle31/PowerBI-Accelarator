"""Unit tests for archive security guards and M credential redaction."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from modelaudit_core.security import (
    DEFAULT_ZIP_LIMITS,
    SecurityError,
    ZipSafetyLimits,
    redact_m_secrets,
    validate_zip_archive,
)


def _write_zip(
    path: Path,
    members: dict[str, bytes],
    compression: int = zipfile.ZIP_DEFLATED,
) -> None:
    with zipfile.ZipFile(path, "w", compression=compression) as zf:
        for name, content in members.items():
            zf.writestr(name, content)


def test_rejects_zip_slip_unix_and_windows(tmp_path: Path) -> None:
    for bad_name in ("../evil.txt", "a/b/../../evil.txt", "..\\evil.txt", "/etc/passwd", "C:\\x"):
        archive = tmp_path / "bad.pbit"
        _write_zip(archive, {bad_name: b"boom"})
        with pytest.raises(SecurityError, match="Unsafe archive entry path"):
            validate_zip_archive(archive)


def test_rejects_zip_bomb_ratio(tmp_path: Path) -> None:
    archive = tmp_path / "bomb.pbit"
    # Highly compressible 2 MiB payload triggers compression ratio check.
    _write_zip(archive, {"DataModelSchema": b"A" * (2 * 1024 * 1024)})
    limits = ZipSafetyLimits(max_compression_ratio=20.0, ratio_check_min_uncompressed=1024)
    with pytest.raises(SecurityError, match="compression ratio"):
        validate_zip_archive(archive, limits=limits)


def test_rejects_corrupted_zip(tmp_path: Path) -> None:
    archive = tmp_path / "corrupt.pbit"
    archive.write_bytes(b"not a zip archive")
    with pytest.raises(SecurityError, match="Invalid or corrupted ZIP"):
        validate_zip_archive(archive)


def test_redacts_m_credentials() -> None:
    raw = (
        'Sql.Database("srv", "db", [Password="SuperSecret123", '
        'ApiKey="abc-def"]), '
        'Web.Contents("https://user:pass@example.com/api?sig=xyz123", '
        '[Headers=[Authorization="Bearer eyJhbGciOiJIUzI1NiJ9.foo.bar"]])'
    )
    redacted = redact_m_secrets(raw)
    assert "SuperSecret123" not in redacted
    assert "abc-def" not in redacted
    assert "user:pass" not in redacted
    assert "xyz123" not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "[REDACTED]" in redacted


def test_default_zip_limits_support_500mib_pbix() -> None:
    assert DEFAULT_ZIP_LIMITS.max_compressed_bytes == 500 * 1024 * 1024
    assert DEFAULT_ZIP_LIMITS.max_member_bytes >= 1536 * 1024 * 1024
    assert DEFAULT_ZIP_LIMITS.max_uncompressed_bytes >= 2 * 1024 * 1024 * 1024
