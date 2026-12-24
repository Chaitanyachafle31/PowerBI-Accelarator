import type {
  AuditReport,
  AuditResponse,
  ExportFormat,
  HealthResponse,
  RuleMetadata,
} from "./types";
import { sanitizeStem } from "./format";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function readErrorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Non-JSON error response; fall through to status text.
  }
  return response.statusText || `Request failed (${response.status})`;
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const res = await fetch("/api/health", { signal });
  if (!res.ok) {
    throw new ApiError(res.status, await readErrorDetail(res));
  }
  return (await res.json()) as HealthResponse;
}

export async function fetchRules(signal?: AbortSignal): Promise<RuleMetadata[]> {
  const res = await fetch("/api/rules", { signal });
  if (!res.ok) {
    throw new ApiError(res.status, await readErrorDetail(res));
  }
  return (await res.json()) as RuleMetadata[];
}

export async function uploadAndAudit(file: File, signal?: AbortSignal): Promise<AuditResponse> {
  const form = new FormData();
  form.append("file", file, file.name);

  const res = await fetch("/api/audit", {
    method: "POST",
    body: form,
    signal,
  });

  if (!res.ok) {
    throw new ApiError(res.status, await readErrorDetail(res));
  }
  return (await res.json()) as AuditResponse;
}

function parseFilenameFromDisposition(header: string | null): string | null {
  if (!header) return null;
  const match = /filename="([^"]+)"/i.exec(header);
  return match?.[1] ?? null;
}

const EXPORT_EXTENSIONS: Record<ExportFormat, string> = {
  csv: ".findings.csv",
  markdown: ".report.md",
  json: ".audit.json",
};

export async function exportAuditReport(fmt: ExportFormat, report: AuditReport): Promise<void> {
  const res = await fetch(`/api/export/${fmt}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(report),
  });

  if (!res.ok) {
    throw new ApiError(res.status, await readErrorDetail(res));
  }

  const blob = await res.blob();
  const filename =
    parseFilenameFromDisposition(res.headers.get("Content-Disposition")) ??
    `${sanitizeStem(report.source_name)}${EXPORT_EXTENSIONS[fmt]}`;

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
