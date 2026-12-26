"""Archive safety guards and credential redaction helpers."""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class SecurityError(ValueError):
    """Raised when an input archive violates safety policies."""


@dataclass(frozen=True)
class ZipSafetyLimits:
    max_compressed_bytes: int = 500 * 1024 * 1024  # 500 MiB
    max_uncompressed_bytes: int = 2 * 1024 * 1024 * 1024  # 2 GiB
    max_member_bytes: int = 1536 * 1024 * 1024  # 1.5 GiB
    max_entries: int = 5_000
    max_compression_ratio: float = 200.0
    ratio_check_min_uncompressed: int = 1024 * 1024  # 1 MiB


DEFAULT_ZIP_LIMITS = ZipSafetyLimits()


def _is_unsafe_zip_member_name(name: str) -> bool:
    if "\x00" in name:
        return True
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return True
    parts = PurePosixPath(normalized).parts
    return ".." in parts


def validate_zip_archive(
    path: Path,
    limits: ZipSafetyLimits = DEFAULT_ZIP_LIMITS,
) -> list[zipfile.ZipInfo]:
    """Validate a ZIP-based Power BI archive (.pbix / .pbit) before reading.

    Guards against:
    - Oversized compressed archives
    - Excessive entry counts
    - Path traversal / zip-slip member names (including Windows separators)
    - Unbounded total/per-member uncompressed sizes and zip bombs
    """
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    compressed_size = path.stat().st_size
    if compressed_size > limits.max_compressed_bytes:
        raise SecurityError(
            f"Archive size ({compressed_size} bytes) exceeds limit "
            f"({limits.max_compressed_bytes} bytes)."
        )

    try:
        with zipfile.ZipFile(path, "r") as zf:
            infos = zf.infolist()
    except zipfile.BadZipFile as exc:
        raise SecurityError(f"Invalid or corrupted ZIP archive: {path.name}") from exc

    if len(infos) > limits.max_entries:
        raise SecurityError(
            f"Archive contains {len(infos)} entries, exceeding limit ({limits.max_entries})."
        )

    total_uncompressed = 0
    for info in infos:
        if _is_unsafe_zip_member_name(info.filename):
            raise SecurityError(f"Unsafe archive entry path detected: {info.filename!r}")

        if info.file_size > limits.max_member_bytes:
            raise SecurityError(
                f"Archive entry {info.filename!r} uncompressed size ({info.file_size} bytes) "
                f"exceeds limit ({limits.max_member_bytes} bytes)."
            )

        total_uncompressed += info.file_size
        if total_uncompressed > limits.max_uncompressed_bytes:
            raise SecurityError(
                f"Total uncompressed size ({total_uncompressed} bytes) exceeds limit "
                f"({limits.max_uncompressed_bytes} bytes)."
            )

        if info.file_size >= limits.ratio_check_min_uncompressed:
            if info.compress_size <= 0:
                raise SecurityError(
                    f"Suspicious zero-byte compressed member: {info.filename!r}"
                )
            ratio = info.file_size / info.compress_size
            if ratio > limits.max_compression_ratio:
                raise SecurityError(
                    f"Archive entry {info.filename!r} compression ratio ({ratio:.1f}x) "
                    f"exceeds limit ({limits.max_compression_ratio:.1f}x)."
                )

    return infos


# Common secret patterns inside Power Query (M) scripts.
_M_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"(?i)(\b(?:password|pwd|secret|client_secret|api[_-]?key|access[_-]?token|"
            r"refresh[_-]?token|sas[_-]?token|sharedaccesskey|accountkey)\b\s*=\s*)([\"'])[^\"']*\2"
        ),
        r'\1"[REDACTED]"',
    ),
    (
        re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*"),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)(sig=)[^&\s\"']+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)(https?://)([^/@\s:]+):([^/@\s]+)@"
        ),
        r"\1[REDACTED]:[REDACTED]@",
    ),
]


def redact_m_secrets(expression: str) -> str:
    """Redact common credentials, tokens, and keys embedded in Power Query (M) expressions."""
    redacted = expression
    for pattern, replacement in _M_SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted
