import { ArrowLeft, BarChart3, CheckCircle2 } from "lucide-react";
import type { FeatureKey, FeatureNavItem } from "../features";

interface FeaturePlaceholderProps {
  feature: FeatureNavItem;
  onNavigate: (feature: FeatureKey) => void;
}

export function FeaturePlaceholder({ feature, onNavigate }: FeaturePlaceholderProps) {
  return (
    <section className="surface-card p-6 sm:p-8">
      <div className="mb-4">
        <h2 className="m-0 text-base font-semibold">Planned Scope</h2>
        <p className="mt-1 mb-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
          This workspace module is queued for a later phase and is not active yet.
        </p>
      </div>

      {feature.highlights && feature.highlights.length > 0 && (
        <ul className="m-0 list-none grid gap-3 p-0 sm:grid-cols-3">
          {feature.highlights.map((line) => (
            <li key={line} className="surface-subtle flex items-start gap-2.5 p-3.5 text-sm leading-relaxed">
              <CheckCircle2
                size={16}
                className="mt-0.5 shrink-0"
                style={{ color: "var(--color-nav-active-text)" }}
                aria-hidden="true"
              />
              <span>{line}</span>
            </li>
          ))}
        </ul>
      )}

      <div
        className="mt-6 flex flex-wrap gap-2.5 border-t pt-5"
        style={{ borderColor: "var(--color-border)" }}
      >
        <button
          type="button"
          onClick={() => onNavigate("home")}
          className="inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-sm font-medium cursor-pointer"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-surface)",
            color: "var(--color-text)",
          }}
        >
          <ArrowLeft size={15} aria-hidden="true" />
          Back to Home
        </button>
        <button
          type="button"
          onClick={() => onNavigate("report-analyser")}
          className="inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium cursor-pointer"
          style={{
            backgroundColor: "var(--color-brand)",
            color: "var(--color-brand-text)",
          }}
        >
          <BarChart3 size={15} aria-hidden="true" />
          Open Report Analyser
        </button>
      </div>
    </section>
  );
}
