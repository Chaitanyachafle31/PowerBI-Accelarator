import { useState } from "react";
import { Download, FileCode2, FileSpreadsheet, FileText } from "lucide-react";
import type { AuditResponse, ExportFormat } from "../types";
import { exportAuditReport } from "../api";
import {
  formatBytes,
  formatDurationMs,
  formatNumber,
  gradeClass,
  scoreAccentVar,
} from "../format";

interface SummaryHeaderProps {
  audit: AuditResponse;
}

const SEVERITY_ORDER: Array<{ key: string; label: string; cls: string }> = [
  { key: "Critical", label: "Critical", cls: "sev-critical" },
  { key: "High", label: "High", cls: "sev-high" },
  { key: "Medium", label: "Medium", cls: "sev-medium" },
  { key: "Info", label: "Info", cls: "sev-info" },
];

export function SummaryHeader({ audit }: SummaryHeaderProps) {
  const { report, processing_ms } = audit;
  const { score, stats } = report;
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const handleExport = async (fmt: ExportFormat) => {
    setExportError(null);
    setExporting(fmt);
    try {
      await exportAuditReport(fmt, report);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  return (
    <section className="space-y-4">
      <div className="surface-card p-5 sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div
              className="flex h-24 w-24 shrink-0 flex-col items-center justify-center rounded-2xl border-2"
              style={{
                borderColor: scoreAccentVar(score.overall_score),
                backgroundColor: "var(--color-surface-subtle)",
              }}
            >
              <span
                className="text-3xl font-bold leading-none tabular-nums"
                style={{ color: scoreAccentVar(score.overall_score) }}
              >
                {score.overall_score}
              </span>
              <span
                className="mt-1 text-[11px] font-medium uppercase tracking-wider"
                style={{ color: "var(--color-text-muted)" }}
              >
                / 100
              </span>
            </div>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="m-0 text-xl font-semibold break-all sm:text-2xl">
                  {report.source_name}
                </h1>
                <span className={`sev-badge ${gradeClass(score.grade)}`}>
                  Grade {score.grade}
                </span>
                <span
                  className="rounded-md px-2 py-0.5 text-xs font-medium uppercase"
                  style={{
                    backgroundColor: "var(--color-surface-subtle)",
                    color: "var(--color-text-muted)",
                    border: "1px solid var(--color-border)",
                  }}
                >
                  .{report.source_format}
                </span>
              </div>

              <p className="mt-1.5 mb-2.5 text-sm" style={{ color: "var(--color-text-muted)" }}>
                <strong>{formatNumber(score.finding_count)}</strong> findings · Total penalty{" "}
                <strong className="tabular-nums">{score.total_penalty.toFixed(1)}</strong> ·{" "}
                {formatBytes(report.file_size_bytes)} · Analyzed in{" "}
                <span className="tabular-nums">{formatDurationMs(processing_ms)}</span>
              </p>

              <div className="flex flex-wrap gap-2">
                {SEVERITY_ORDER.map(({ key, label, cls }) => {
                  const count = score.counts_by_severity[key] ?? 0;
                  return (
                    <span key={key} className={`sev-badge ${cls} tabular-nums`}>
                      {label}: {count}
                    </span>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="flex flex-col items-start gap-2 lg:items-end">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className="inline-flex items-center gap-1 text-xs font-medium"
                style={{ color: "var(--color-text-muted)" }}
              >
                <Download size={13} aria-hidden="true" />
                Export:
              </span>
              <button
                type="button"
                disabled={exporting !== null}
                onClick={() => handleExport("csv")}
                className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-surface)",
                  color: "var(--color-text)",
                }}
              >
                <FileSpreadsheet size={14} aria-hidden="true" />
                {exporting === "csv" ? "Exporting…" : "CSV"}
              </button>
              <button
                type="button"
                disabled={exporting !== null}
                onClick={() => handleExport("markdown")}
                className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-surface)",
                  color: "var(--color-text)",
                }}
              >
                <FileText size={14} aria-hidden="true" />
                {exporting === "markdown" ? "Exporting…" : "Markdown"}
              </button>
              <button
                type="button"
                disabled={exporting !== null}
                onClick={() => handleExport("json")}
                className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-surface)",
                  color: "var(--color-text)",
                }}
              >
                <FileCode2 size={14} aria-hidden="true" />
                {exporting === "json" ? "Exporting…" : "JSON"}
              </button>
            </div>
            {exportError && (
              <p className="m-0 text-xs" style={{ color: "var(--color-critical)" }} role="alert">
                {exportError}
              </p>
            )}
          </div>
        </div>

        <div
          className="mt-5 grid grid-cols-2 gap-3 border-t pt-4 sm:grid-cols-3 lg:grid-cols-6"
          style={{ borderColor: "var(--color-border)" }}
        >
          {[
            { label: "Tables", value: stats.table_count },
            { label: "Columns", value: stats.column_count },
            { label: "Relationships", value: stats.relationship_count },
            { label: "Measures", value: stats.measure_count },
            { label: "Calc Columns", value: stats.calculated_column_count },
            { label: "Power Queries", value: stats.power_query_count },
          ].map((item) => (
            <div key={item.label} className="surface-subtle px-3 py-2.5">
              <div
                className="text-[11px] font-medium uppercase tracking-wider"
                style={{ color: "var(--color-text-muted)" }}
              >
                {item.label}
              </div>
              <div className="mt-0.5 text-lg font-semibold tabular-nums">
                {formatNumber(item.value)}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {score.category_scores.map((cat) => (
          <div key={cat.category} className="surface-card p-4">
            <div className="mb-2 flex items-baseline justify-between gap-2">
              <span className="text-sm font-semibold">{cat.category}</span>
              <span
                className="text-sm font-bold tabular-nums"
                style={{ color: scoreAccentVar(cat.score) }}
              >
                {cat.score}/100
              </span>
            </div>
            <progress
              className="audit-progress"
              max={100}
              value={cat.score}
              aria-label={`${cat.category} score ${cat.score} out of 100`}
              style={
                {
                  "--progress-bar-fill": scoreAccentVar(cat.score),
                } as React.CSSProperties
              }
            />
            <div
              className="mt-2 flex items-center justify-between text-xs tabular-nums"
              style={{ color: "var(--color-text-muted)" }}
            >
              <span>{cat.finding_count} findings</span>
              <span>−{cat.penalty.toFixed(1)} pts</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
