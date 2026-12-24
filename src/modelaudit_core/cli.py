"""Command-line interface for ModelAudit Phase 1."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from modelaudit_core.parsers import load_model
from modelaudit_core.rules import audit_model


def _format_summary(report_json: str, *, use_json: bool) -> str:
    return report_json if use_json else report_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="modelaudit",
        description="Deterministic Power BI (.pbix / .pbit) semantic-model auditor.",
    )
    parser.add_argument("path", type=Path, help="Path to a .pbix or .pbit file.")
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=None,
        help="Optional output path for the JSON audit report.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit compact single-line JSON instead of pretty-printed JSON.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print a human-readable summary to stdout instead of full JSON.",
    )
    args = parser.parse_args(argv)

    model = load_model(args.path)
    report = audit_model(model)
    indent = None if args.compact else 2
    payload = report.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.write_text(payload + "\n", encoding="utf-8")

    if args.summary:
        s = report.score
        st = report.stats
        print(
            f"Model: {report.source_name} "
            f"(.{report.source_format}, {report.file_size_bytes:,} bytes)"
        )
        print(
            f"Score: {s.overall_score}/100 (Grade {s.grade}) | "
            f"Findings: {s.finding_count} | Penalty: {s.total_penalty}"
        )
        print(
            f"Inventory: {st.table_count} tables, {st.column_count} columns, "
            f"{st.relationship_count} relationships, {st.measure_count} measures, "
            f"{st.calculated_column_count} calc columns"
        )
        print("Severity:", ", ".join(f"{k}={v}" for k, v in s.counts_by_severity.items()))
        if report.findings:
            print("\nTop findings:")
            for f in report.findings[:10]:
                print(f"  [{f.severity_label}] {f.rule_id} -> {f.object_ref}: {f.message}")
        if report.skipped_rules:
            print("\nSkipped rules:")
            for sk in report.skipped_rules:
                print(f"  - {sk.rule_id}: {sk.reason}")
        return 0

    if args.output is None:
        sys.stdout.write(payload + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
