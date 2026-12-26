import { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileArchive,
  ShieldCheck,
  Upload,
} from "lucide-react";
import type { HealthResponse, RuleMetadata } from "../types";
import { formatBytes, severityClass } from "../format";

interface UploadViewProps {
  health: HealthResponse | null;
  healthError: string | null;
  rules: RuleMetadata[];
  uploading: boolean;
  error: string | null;
  onFileSelected: (file: File) => void;
  showHeader?: boolean;
  showRules?: boolean;
}

const ACCEPTED_EXTENSIONS = [".pbix", ".pbit"];

function hasAllowedExtension(name: string): boolean {
  const lower = name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export function UploadView({
  health,
  healthError,
  rules,
  uploading,
  error,
  onFileSelected,
  showHeader = false,
  showRules = true,
}: UploadViewProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);

  const maxBytes = health?.max_upload_bytes ?? 500 * 1024 * 1024;

  const acceptFile = (file: File | null | undefined) => {
    setLocalError(null);
    if (!file) return;

    if (!hasAllowedExtension(file.name)) {
      setLocalError(
        `Unsupported file "${file.name}". Please select a Power BI .pbix or .pbit file.`
      );
      return;
    }

    if (file.size === 0) {
      setLocalError("The selected file is empty.");
      return;
    }

    if (file.size > maxBytes) {
      setLocalError(
        `File size (${formatBytes(file.size)}) exceeds the ${formatBytes(maxBytes)} limit.`
      );
      return;
    }

    setSelectedName(file.name);
    onFileSelected(file);
  };

  const displayError = localError ?? error;

  return (
    <div className="space-y-6">
      <section className="surface-card p-6 sm:p-8">
        {showHeader && (
          <div className="mb-6 max-w-2xl">
            <div
              className="mb-2 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium"
              style={{
                backgroundColor: "var(--color-brand-soft)",
                color: "var(--color-brand)",
              }}
            >
              <ShieldCheck size={14} aria-hidden="true" />
              Ephemeral Analysis · Zero Raw Rows Stored
            </div>
            <h1 className="m-0 text-2xl font-semibold tracking-tight sm:text-3xl">
              Audit your Power BI semantic model
            </h1>
            <p className="mt-2 mb-0 text-sm leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
              Upload a .pbix or .pbit file to get a deterministic health score, prioritized
              best-practice findings, an interactive relationship diagram, and VertiPaq column
              footprint analysis.
            </p>
          </div>
        )}

        <div
          onDragOver={(event) => {
            event.preventDefault();
            if (!uploading) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            if (!uploading) {
              acceptFile(event.dataTransfer.files?.[0]);
            }
          }}
          className="relative rounded-xl border-2 border-dashed p-8 text-center transition-colors sm:p-12"
          style={{
            borderColor: dragging ? "var(--color-brand)" : "var(--color-border-strong)",
            backgroundColor: dragging ? "var(--color-brand-soft)" : "var(--color-surface-subtle)",
          }}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pbix,.pbit"
            disabled={uploading}
            aria-label="Choose a Power BI .pbix or .pbit file"
            className="sr-only"
            onChange={(event) => {
              acceptFile(event.target.files?.[0]);
              event.target.value = "";
            }}
          />

          <div
            className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl"
            style={{
              backgroundColor: "var(--color-surface)",
              border: "1px solid var(--color-border)",
              color: "var(--color-brand)",
            }}
          >
            {uploading ? (
              <FileArchive size={22} aria-hidden="true" />
            ) : (
              <Upload size={22} aria-hidden="true" />
            )}
          </div>

          {uploading ? (
            <div className="mx-auto max-w-md space-y-3" role="status" aria-live="polite">
              <p className="m-0 text-sm font-medium">
                Analyzing <span className="font-mono">{selectedName ?? "model"}</span>…
              </p>
              <progress
                className="audit-progress"
                aria-label="Analyzing Power BI file"
              />
              <p className="m-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
                Streaming into an isolated temp directory; deleted immediately after audit.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="m-0 text-base font-medium">
                Drop your <code className="font-mono">.pbix</code> or{" "}
                <code className="font-mono">.pbit</code> file here
              </p>
              <p className="m-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
                Max upload size: {formatBytes(maxBytes)} · Processed locally, never stored
              </p>
              <div className="pt-2">
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-medium cursor-pointer transition-opacity hover:opacity-90"
                  style={{
                    backgroundColor: "var(--color-brand)",
                    color: "var(--color-brand-text)",
                  }}
                >
                  <Upload size={16} aria-hidden="true" />
                  Select Power BI File
                </button>
              </div>
            </div>
          )}
        </div>

        {displayError && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm"
            style={{
              backgroundColor: "var(--color-critical-soft)",
              borderColor: "color-mix(in srgb, var(--color-critical) 35%, transparent)",
              color: "var(--color-critical)",
            }}
          >
            <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
            <span>{displayError}</span>
          </div>
        )}

        <div
          className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-xs"
          style={{
            borderColor: "var(--color-border)",
            color: "var(--color-text-muted)",
          }}
        >
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span>
              <strong>Zero row data:</strong> metadata &amp; VertiPaq stats only
            </span>
            <span>
              <strong>Redaction:</strong> common M credential literals masked
            </span>
            <span>
              <strong>Zip safety:</strong> zip-slip &amp; bomb guards enabled
            </span>
          </div>
          <div className="inline-flex items-center gap-1.5">
            {health ? (
              <>
                <CheckCircle2
                  size={14}
                  aria-hidden="true"
                  style={{ color: "var(--color-good)" }}
                />
                <span>
                  API v{health.api_version} · Core v{health.core_version}
                </span>
              </>
            ) : healthError ? (
              <>
                <AlertCircle
                  size={14}
                  aria-hidden="true"
                  style={{ color: "var(--color-critical)" }}
                />
                <span>API unreachable: {healthError}</span>
              </>
            ) : (
              <span>Checking API status…</span>
            )}
          </div>
        </div>
      </section>

      {showRules && rules.length > 0 && (
        <section className="surface-card p-6">
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="m-0 text-base font-semibold">
              Deterministic Rule Catalog ({rules.length} checks)
            </h2>
            <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
              Repeatable static &amp; metadata analysis — no LLM scoring
            </span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {rules.map((rule) => (
              <div key={rule.rule_id} className="surface-subtle p-3.5">
                <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                  <code className="text-xs font-semibold">{rule.rule_id}</code>
                  <span className={`sev-badge ${severityClass(rule.severity)}`}>
                    {rule.severity_label}
                  </span>
                </div>
                <div className="text-sm font-medium">{rule.name}</div>
                <p
                  className="mt-1 mb-0 text-xs leading-relaxed"
                  style={{ color: "var(--color-text-muted)" }}
                >
                  {rule.description}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
