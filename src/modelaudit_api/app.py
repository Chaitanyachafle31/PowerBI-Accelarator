"""FastAPI application wrapping modelaudit_core with ephemeral uploads."""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path, PurePosixPath
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from modelaudit_api import __version__ as api_version
from modelaudit_api.exports import (
    export_findings_csv,
    export_report_markdown,
    safe_download_stem,
)
from modelaudit_api.graph import build_model_graph, build_top_columns
from modelaudit_api.schemas import AuditResponse, HealthResponse, RuleMetadata
from modelaudit_core import __version__ as core_version
from modelaudit_core.parsers import load_model
from modelaudit_core.rules import ALL_RULES, audit_model
from modelaudit_core.schemas import AuditReport, SourceFormat
from modelaudit_core.scorer import SEVERITY_LABELS
from modelaudit_core.security import DEFAULT_ZIP_LIMITS, SecurityError, ZipSafetyLimits

DEFAULT_MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MiB
CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MiB
SUPPORTED_UPLOAD_FORMATS: tuple[SourceFormat, ...] = ("pbix", "pbit")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


def _sanitize_upload_filename(raw_name: str | None) -> str:
    if not raw_name:
        return ""
    # Strip both POSIX and Windows directory components.
    cleaned = raw_name.replace("\\", "/")
    return PurePosixPath(cleaned).name.strip()


def _parse_cors_origins() -> list[str]:
    raw = os.getenv(
        "MODELAUDIT_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app(*, max_upload_bytes: int | None = None) -> FastAPI:
    effective_max_bytes = (
        max_upload_bytes
        if max_upload_bytes is not None
        else int(os.getenv("MODELAUDIT_MAX_UPLOAD_BYTES", str(DEFAULT_MAX_UPLOAD_BYTES)))
    )
    zip_limits = ZipSafetyLimits(
        max_compressed_bytes=max(effective_max_bytes, 1),
        max_uncompressed_bytes=max(
            DEFAULT_ZIP_LIMITS.max_uncompressed_bytes, effective_max_bytes * 4
        ),
        max_member_bytes=max(DEFAULT_ZIP_LIMITS.max_member_bytes, effective_max_bytes * 3),
        max_entries=DEFAULT_ZIP_LIMITS.max_entries,
        max_compression_ratio=DEFAULT_ZIP_LIMITS.max_compression_ratio,
        ratio_check_min_uncompressed=DEFAULT_ZIP_LIMITS.ratio_check_min_uncompressed,
    )

    application = FastAPI(
        title="ModelAudit API",
        description=(
            "Deterministic Power BI semantic-model auditor API. "
            "Uploads are processed ephemerally and deleted immediately after analysis."
        ),
        version=api_version,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=_parse_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @application.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(
            api_version=api_version,
            core_version=core_version,
            max_upload_bytes=effective_max_bytes,
            supported_formats=list(SUPPORTED_UPLOAD_FORMATS),
        )

    @application.get("/api/rules", response_model=list[RuleMetadata], tags=["rules"])
    def list_rules() -> list[RuleMetadata]:
        return [
            RuleMetadata(
                rule_id=rule.rule_id,
                name=rule.name,
                category=rule.category,
                severity=rule.severity,
                severity_label=SEVERITY_LABELS[rule.severity],
                description=rule.description,
                recommendation=rule.recommendation,
                applicable_formats=list(rule.applicable_formats),
            )
            for rule in ALL_RULES
        ]

    @application.post("/api/audit", response_model=AuditResponse, tags=["audit"])
    async def audit_upload(file: UploadFile = File(...)) -> AuditResponse:  # noqa: B008
        started = time.perf_counter()
        display_name = _sanitize_upload_filename(file.filename)
        suffix = Path(display_name).suffix.lower()

        if not display_name or suffix.lstrip(".") not in SUPPORTED_UPLOAD_FORMATS:
            await file.close()
            raise HTTPException(
                status_code=415,
                detail=(
                    f"Unsupported file type {suffix or '<none>'!r}. "
                    "Upload a .pbix or .pbit file."
                ),
            )

        try:
            with tempfile.TemporaryDirectory(prefix="modelaudit_") as tmp_dir:
                # Never write the user-supplied filename to disk.
                target_path = Path(tmp_dir) / f"upload{suffix}"
                bytes_written = 0

                with target_path.open("wb") as out:
                    while True:
                        chunk = await file.read(CHUNK_SIZE_BYTES)
                        if not chunk:
                            break
                        bytes_written += len(chunk)
                        if bytes_written > effective_max_bytes:
                            raise HTTPException(
                                status_code=413,
                                detail=(
                                    f"Upload exceeds maximum allowed size of "
                                    f"{effective_max_bytes} bytes."
                                ),
                            )
                        out.write(chunk)

                if bytes_written == 0:
                    raise HTTPException(status_code=400, detail="Uploaded file is empty.")

                try:
                    model = load_model(target_path, zip_limits=zip_limits)
                except SecurityError as exc:
                    raise HTTPException(status_code=400, detail=str(exc)) from exc
                except ValueError as exc:
                    raise HTTPException(status_code=415, detail=str(exc)) from exc
                except Exception as exc:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Failed to parse Power BI archive: {type(exc).__name__}.",
                    ) from exc

                # Preserve the sanitized original basename in metadata and findings.
                original_internal_name = model.source_name
                model = model.model_copy(update={"source_name": display_name})
                report = audit_model(model)
                updated_findings = [
                    f.model_copy(update={"object_ref": display_name})
                    if f.object_type == "model" and f.object_ref == original_internal_name
                    else f
                    for f in report.findings
                ]
                if updated_findings != report.findings:
                    report = report.model_copy(update={"findings": updated_findings})

                graph = build_model_graph(model, report)
                top_columns = build_top_columns(model)
        finally:
            await file.close()

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return AuditResponse(
            report=report,
            graph=graph,
            top_columns=top_columns,
            processing_ms=elapsed_ms,
        )

    @application.post("/api/export/{fmt}", tags=["export"])
    def export_report(
        fmt: Literal["csv", "markdown", "json"],
        report: AuditReport,
    ) -> Response:
        stem = safe_download_stem(report.source_name)
        if fmt == "csv":
            body = export_findings_csv(report)
            return PlainTextResponse(
                content=body,
                media_type="text/csv; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="{stem}.findings.csv"'
                },
            )
        if fmt == "markdown":
            body = export_report_markdown(report)
            return PlainTextResponse(
                content=body,
                media_type="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="{stem}.report.md"'
                },
            )
        return PlainTextResponse(
            content=report.model_dump_json(indent=2),
            media_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{stem}.audit.json"'
            },
        )

    return application


app = create_app()
