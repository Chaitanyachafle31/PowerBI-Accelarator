import { Database } from "lucide-react";
import type { ColumnStatItem } from "../types";
import { formatBytes, formatNumber } from "../format";

interface VertiPaqPanelProps {
  columns: ColumnStatItem[];
  hasVertipaqStats: boolean;
}

export function VertiPaqPanel({ columns, hasVertipaqStats }: VertiPaqPanelProps) {
  if (!hasVertipaqStats || columns.length === 0) {
    return (
      <div className="surface-card p-10 text-center">
        <div
          className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl"
          style={{
            backgroundColor: "var(--color-surface-subtle)",
            color: "var(--color-text-muted)",
          }}
        >
          <Database size={20} aria-hidden="true" />
        </div>
        <h2 className="m-0 text-base font-semibold">VertiPaq statistics unavailable</h2>
        <p
          className="mx-auto mt-1.5 mb-0 max-w-md text-sm"
          style={{ color: "var(--color-text-muted)" }}
        >
          Column compression metrics (dictionary, hash index, data size, and cardinality) are only
          present inside populated <code>.pbix</code> files — template (<code>.pbit</code>) files
          do not carry VertiPaq data.
        </p>
      </div>
    );
  }

  const maxBytes = Math.max(...columns.map((c) => c.total_bytes), 1);

  return (
    <div className="surface-card p-5">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="m-0 text-base font-semibold">
            Top Columns by VertiPaq Footprint ({columns.length})
          </h2>
          <p className="mt-0.5 mb-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
            Breakdown of dictionary, hash index, and data segment sizes — no raw row values.
          </p>
        </div>
        <div
          className="flex flex-wrap items-center gap-3 text-xs"
          style={{ color: "var(--color-text-muted)" }}
        >
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-brand)" }}
            />
            Dictionary
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-info)" }}
            />
            Hash Index
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--color-warn)" }}
            />
            Data
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {columns.map((col) => {
          const dict = col.dictionary_bytes ?? 0;
          const hash = col.hash_index_bytes ?? 0;
          const data = col.data_size_bytes ?? 0;
          const dictPct = (dict / maxBytes) * 100;
          const hashPct = (hash / maxBytes) * 100;
          const dataPct = (data / maxBytes) * 100;

          return (
            <div key={`${col.table_name}.${col.column_name}`} className="surface-subtle p-3">
              <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2 min-w-0">
                  <span className="font-mono text-xs font-semibold break-all">
                    {col.table_name}[{col.column_name}]
                  </span>
                  {col.data_type && (
                    <span
                      className="rounded px-1.5 py-0.5 text-[10px] font-medium"
                      style={{
                        backgroundColor: "var(--color-surface)",
                        color: "var(--color-text-muted)",
                        border: "1px solid var(--color-border)",
                      }}
                    >
                      {col.data_type}
                    </span>
                  )}
                  {col.is_calculated && (
                    <span className="sev-badge sev-medium" style={{ fontSize: "10px", padding: "0.18rem 0.45rem" }}>
                      Calculated
                    </span>
                  )}
                </div>
                <span className="text-xs font-semibold tabular-nums">
                  {formatBytes(col.total_bytes)}
                </span>
              </div>

              <div
                className="flex h-2.5 w-full overflow-hidden rounded-full"
                style={{ backgroundColor: "var(--color-surface)" }}
                aria-hidden="true"
              >
                <div style={{ width: `${dictPct}%`, backgroundColor: "var(--color-brand)" }} />
                <div style={{ width: `${hashPct}%`, backgroundColor: "var(--color-info)" }} />
                <div style={{ width: `${dataPct}%`, backgroundColor: "var(--color-warn)" }} />
              </div>

              <div
                className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[11px] tabular-nums"
                style={{ color: "var(--color-text-muted)" }}
              >
                <span>Cardinality: {formatNumber(col.cardinality)}</span>
                <span>Dict: {formatBytes(dict)}</span>
                <span>Hash: {formatBytes(hash)}</span>
                <span>Data: {formatBytes(data)}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
