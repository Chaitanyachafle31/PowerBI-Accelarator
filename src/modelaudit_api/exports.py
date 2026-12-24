"""Stateless report exporters with CSV formula-injection neutralization."""

from __future__ import annotations

import csv
import io
import re

from modelaudit_core.schemas import AuditReport

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_download_stem(source_name: str) -> str:
    stem = source_name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." in stem:
        stem = stem.rsplit(".", 1)[0]
    cleaned = _SAFE_FILENAME_RE.sub("_", stem).strip("._")
    return cleaned or "modelaudit_report"


def _csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def export_findings_csv(report: AuditReport) -> str:
    """Serialize findings to CSV with spreadsheet formula-injection protection."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "rule_id",
            "rule_name",
            "category",
            "severity",
            "severity_label",
            "object_type",
            "object_ref",
            "message",
            "recommendation",
        ]
    )
    for finding in report.findings:
        writer.writerow(
            [
                _csv_cell(finding.rule_id),
                _csv_cell(finding.rule_name),
                _csv_cell(finding.category),
                _csv_cell(finding.severity),
                _csv_cell(finding.severity_label),
                _csv_cell(finding.object_type),
                _csv_cell(finding.object_ref),
                _csv_cell(finding.message),
                _csv_cell(finding.recommendation),
            ]
        )
    return buf.getvalue()


def export_report_markdown(report: AuditReport) -> str:
    """Render a deterministic Markdown assessment report."""
    lines = [
        f"# ModelAudit Report — {report.source_name}",
        "",
        f"- **Format:** `.{report.source_format}` ({report.file_size_bytes:,} bytes)",
        f"- **Health Score:** **{report.score.overall_score}/100 (Grade {report.score.grade})**",
        f"- **Total Penalty:** {report.score.total_penalty}",
        (
            f"- **Inventory:** {report.stats.table_count} tables, "
            f"{report.stats.column_count} columns, "
            f"{report.stats.relationship_count} relationships, "
            f"{report.stats.measure_count} measures, "
            f"{report.stats.calculated_column_count} calculated columns"
        ),
        "",
        "## Category Scores",
        "",
        "| Category | Score | Penalty | Findings |",
        "| --- | ---: | ---: | ---: |",
    ]
    for cat in report.score.category_scores:
        lines.append(
            f"| {cat.category} | {cat.score}/100 | {cat.penalty} | {cat.finding_count} |"
        )

    lines.extend(["", f"## Findings ({report.score.finding_count})", ""])
    if not report.findings:
        lines.append("No best-practice violations detected.")
    else:
        lines.extend(
            [
                "| Severity | Rule | Object | Message | Recommendation |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for f in report.findings:
            obj = f.object_ref.replace("|", "\\|")
            msg = f.message.replace("|", "\\|")
            rec = f.recommendation.replace("|", "\\|")
            lines.append(f"| {f.severity_label} | `{f.rule_id}` | `{obj}` | {msg} | {rec} |")

    if report.skipped_rules:
        lines.extend(["", "## Skipped Rules (Metadata Limits)", ""])
        for skipped in report.skipped_rules:
            lines.append(f"- **`{skipped.rule_id}`** ({skipped.rule_name}): {skipped.reason}")

    if report.parser_notes:
        lines.extend(["", "## Parser Notes", ""])
        for note in report.parser_notes:
            lines.append(f"- {note}")

    lines.append("")
    return "\n".join(lines)
