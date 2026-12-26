import { Clock3, ShieldCheck, Upload } from "lucide-react";
import type { FeatureNavItem } from "../features";

interface CategoryHeaderProps {
  feature: FeatureNavItem;
  subtitleOverride?: string;
  hasAudit: boolean;
  onResetAudit: () => void;
}

export function CategoryHeader({
  feature,
  subtitleOverride,
  hasAudit,
  onResetAudit,
}: CategoryHeaderProps) {
  const Icon = feature.icon;
  const isLive = feature.status === "live";

  return (
    <section
      className="category-hero mb-6"
      aria-labelledby={`category-heading-${feature.key}`}
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-start gap-3.5 min-w-0">
          <div
            className="category-hero-icon shrink-0"
            data-status={feature.status}
            aria-hidden="true"
          >
            <Icon size={22} />
          </div>

          <div className="min-w-0">
            <div className="mb-1.5 flex flex-wrap items-center gap-2">
              <span className="category-eyebrow">{feature.eyebrow}</span>
              {isLive ? (
                <span className="category-status category-status-live">
                  <span className="category-status-dot" aria-hidden="true" />
                  Live
                </span>
              ) : (
                <span className="category-status category-status-planned">
                  <Clock3 size={12} aria-hidden="true" />
                  Planned
                </span>
              )}
            </div>

            <h1
              id={`category-heading-${feature.key}`}
              className="m-0 text-xl font-semibold tracking-tight sm:text-2xl"
            >
              {feature.header}
            </h1>
            <p
              className="mt-1 mb-0 max-w-3xl text-sm leading-relaxed"
              style={{ color: "var(--color-text-muted)" }}
            >
              {subtitleOverride ?? feature.subheader}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {isLive && (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium"
              style={{
                backgroundColor: "var(--color-good-soft)",
                color: "var(--color-good)",
              }}
            >
              <ShieldCheck size={12} aria-hidden="true" />
              Ephemeral · Zero Rows Saved
            </span>
          )}

          {isLive && hasAudit && (
            <button
              type="button"
              onClick={onResetAudit}
              className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer"
              style={{
                borderColor: "var(--color-border)",
                backgroundColor: "var(--color-surface)",
                color: "var(--color-text)",
              }}
            >
              <Upload size={13} aria-hidden="true" />
              Audit another file
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
