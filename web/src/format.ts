import type { GradeBand, SeverityLabel, TableRole } from "./types";

const numFormatter = new Intl.NumberFormat(undefined);

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return numFormatter.format(value);
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return "—";
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** idx;
  return `${value >= 100 || idx === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[idx]}`;
}

export function formatDurationMs(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function severityClass(severity: number | SeverityLabel): string {
  if (severity === 3 || severity === "Critical") return "sev-critical";
  if (severity === 2 || severity === "High") return "sev-high";
  if (severity === 1 || severity === "Medium") return "sev-medium";
  return "sev-info";
}

export function severityLabelFromNumber(severity: number | null | undefined): SeverityLabel {
  if (severity === 3) return "Critical";
  if (severity === 2) return "High";
  if (severity === 1) return "Medium";
  return "Info";
}

export function gradeClass(grade: GradeBand): string {
  switch (grade) {
    case "A":
      return "grade-a";
    case "B":
      return "grade-b";
    case "C":
      return "grade-c";
    case "D":
      return "grade-d";
    default:
      return "grade-f";
  }
}

export function scoreAccentVar(score: number): string {
  if (score >= 85) return "var(--color-good)";
  if (score >= 70) return "var(--color-info)";
  if (score >= 55) return "var(--color-warn)";
  return "var(--color-critical)";
}

export function roleLabel(role: TableRole): string {
  switch (role) {
    case "fact":
      return "Fact";
    case "dimension":
      return "Dimension";
    case "disconnected":
      return "Disconnected";
    case "auto_date":
      return "Auto Date";
    case "measures":
      return "Measures";
  }
}

export function formatCardinalityShort(cardinality: string | null): string {
  if (!cardinality) return "rel";
  const lower = cardinality.toLowerCase();
  if (lower.includes("many") && lower.includes("one")) {
    return lower.startsWith("many") ? "*:1" : "1:*";
  }
  if (lower.includes("manytomany") || lower.includes("many-to-many") || lower === "*:*") {
    return "*:*";
  }
  if (lower.includes("onetoone") || lower.includes("one-to-one") || lower === "1:1") {
    return "1:1";
  }
  return cardinality;
}

export function sanitizeStem(filename: string): string {
  const base = filename.replace(/\.[^.]+$/, "");
  const cleaned = base.replace(/[^A-Za-z0-9._-]+/g, "_").replace(/^_+|_+$/g, "");
  return cleaned.slice(0, 80) || "modelaudit_report";
}
