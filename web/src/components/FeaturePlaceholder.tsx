import { ArrowLeft, BarChart3, Clock3 } from "lucide-react";
import type { FeatureKey, FeatureNavItem } from "../features";

interface FeaturePlaceholderProps {
  feature: FeatureNavItem;
  onNavigate: (feature: FeatureKey) => void;
}

export function FeaturePlaceholder({ feature, onNavigate }: FeaturePlaceholderProps) {
  return (
    <div className="mx-auto max-w-3xl">
      <section className="surface-card p-6 sm:p-8">
        <div
          className="mb-3 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium"
          style={{
            backgroundColor: "var(--color-info-soft)",
            color: "var(--color-info)",
          }}
        >
          <Clock3 size={13} aria-hidden="true" />
          Planned Feature · Coming Soon
        </div>

        <h1 className="m-0 text-2xl font-semibold tracking-tight">{feature.label}</h1>
        <p
          className="mt-2 mb-0 text-sm leading-relaxed"
          style={{ color: "var(--color-text-muted)" }}
        >
          {feature.description}
        </p>

        {feature.highlights && feature.highlights.length > 0 && (
          <div className="mt-5 surface-subtle p-4">
            <div
              className="mb-2 text-xs font-semibold uppercase tracking-wider"
              style={{ color: "var(--color-text-muted)" }}
            >
              Planned Scope
            </div>
            <ul
              className="m-0 list-disc space-y-1.5 pl-5 text-sm leading-relaxed"
              style={{ color: "var(--color-text)" }}
            >
              {feature.highlights.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="mt-6 flex flex-wrap gap-2.5">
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
    </div>
  );
}
