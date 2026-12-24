import { CheckCircle2, Info, MinusCircle } from "lucide-react";
import type { AuditReport } from "../types";

interface MetadataPanelProps {
  report: AuditReport;
}

export function MetadataPanel({ report }: MetadataPanelProps) {
  const capEntries = [
    { label: "Column visibility (IsHidden)", available: report.capabilities.has_column_visibility },
    { label: "Table visibility (IsHidden)", available: report.capabilities.has_table_visibility },
    {
      label: "Measure format strings",
      available: report.capabilities.has_measure_format_string,
    },
    { label: "VertiPaq column statistics", available: report.capabilities.has_vertipaq_stats },
    { label: "Table row counts", available: report.capabilities.has_row_counts },
    { label: "Power Query (M) expressions", available: report.capabilities.has_power_query },
  ];

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section className="surface-card p-5">
        <h2 className="m-0 mb-3 text-base font-semibold">
          Skipped Rules ({report.skipped_rules.length})
        </h2>
        {report.skipped_rules.length === 0 ? (
          <p className="m-0 text-sm" style={{ color: "var(--color-text-muted)" }}>
            All rules executed against this model.
          </p>
        ) : (
          <ul className="m-0 list-none space-y-2.5 p-0">
            {report.skipped_rules.map((rule) => (
              <li key={rule.rule_id} className="surface-subtle p-3">
                <div className="mb-1 flex flex-wrap items-center gap-2">
                  <code className="text-xs font-semibold">{rule.rule_id}</code>
                  <span className="text-xs font-medium">{rule.rule_name}</span>
                </div>
                <p className="m-0 text-xs leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
                  {rule.reason}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="space-y-4">
        <section className="surface-card p-5">
          <h2 className="m-0 mb-3 text-base font-semibold">
            Parser Metadata Capabilities (.{report.source_format})
          </h2>
          <ul className="m-0 list-none space-y-2 p-0">
            {capEntries.map((cap) => (
              <li
                key={cap.label}
                className="flex items-center justify-between gap-2 border-b pb-2 text-sm last:border-b-0 last:pb-0"
                style={{ borderColor: "var(--color-border)" }}
              >
                <span>{cap.label}</span>
                {cap.available ? (
                  <span
                    className="inline-flex items-center gap-1 text-xs font-medium"
                    style={{ color: "var(--color-good)" }}
                  >
                    <CheckCircle2 size={14} aria-hidden="true" />
                    Exposed
                  </span>
                ) : (
                  <span
                    className="inline-flex items-center gap-1 text-xs font-medium"
                    style={{ color: "var(--color-text-muted)" }}
                  >
                    <MinusCircle size={14} aria-hidden="true" />
                    Unavailable
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>

        {report.parser_notes.length > 0 && (
          <section className="surface-card p-5">
            <h2 className="m-0 mb-3 flex items-center gap-1.5 text-base font-semibold">
              <Info size={16} aria-hidden="true" style={{ color: "var(--color-info)" }} />
              Parser Notes
            </h2>
            <ul className="m-0 list-disc space-y-1.5 pl-5 text-xs leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
              {report.parser_notes.map((note, idx) => (
                <li key={idx}>{note}</li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
