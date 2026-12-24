import { Suspense, lazy, useEffect, useId, useRef, useState } from "react";
import {
  AlertTriangle,
  Database,
  GitFork,
  Info,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { ApiError, fetchHealth, fetchRules, uploadAndAudit } from "./api";
import type { AuditResponse, Finding, HealthResponse, RuleMetadata } from "./types";
import { ThemeToggle } from "./components/ThemeToggle";
import { UploadView } from "./components/UploadView";
import { SummaryHeader } from "./components/SummaryHeader";
import { FindingsTable } from "./components/FindingsTable";
import { FindingDialog } from "./components/FindingDialog";
import { VertiPaqPanel } from "./components/VertiPaqPanel";
import { MetadataPanel } from "./components/MetadataPanel";

const RelationshipDiagram = lazy(() =>
  import("./components/RelationshipDiagram").then((mod) => ({
    default: mod.RelationshipDiagram,
  }))
);

type TabKey = "findings" | "diagram" | "vertipaq" | "metadata";

const TABS: Array<{ key: TabKey; label: string; icon: typeof AlertTriangle }> = [
  { key: "findings", label: "Findings", icon: AlertTriangle },
  { key: "diagram", label: "Relationship Diagram", icon: GitFork },
  { key: "vertipaq", label: "VertiPaq Footprint", icon: Database },
  { key: "metadata", label: "Skipped & Metadata", icon: Info },
];

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [rules, setRules] = useState<RuleMetadata[]>([]);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>("findings");
  const [selectedFinding, setSelectedFinding] = useState<Finding | null>(null);

  const tabIdPrefix = useId();
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then(setHealth)
      .catch((err) => {
        if (err?.name !== "AbortError") {
          setHealthError(err instanceof Error ? err.message : "Failed to connect");
        }
      });

    fetchRules(controller.signal)
      .then(setRules)
      .catch(() => {
        // Non-fatal; rules catalog preview is optional.
      });

    return () => controller.abort();
  }, []);

  const handleFileSelected = async (file: File) => {
    setUploadError(null);
    setUploading(true);
    try {
      const response = await uploadAndAudit(file);
      setAudit(response);
      setActiveTab("findings");
      setSelectedFinding(null);
    } catch (err) {
      if (err instanceof ApiError) {
        setUploadError(`(${err.status}) ${err.message}`);
      } else {
        setUploadError(err instanceof Error ? err.message : "Upload failed.");
      }
    } finally {
      setUploading(false);
    }
  };

  const selectTab = (index: number, focus = false) => {
    const target = TABS[index];
    if (!target) return;
    setActiveTab(target.key);
    if (focus) {
      const btn = tabRefs.current[index];
      btn?.focus();
      btn?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  };

  const handleTabKeyDown = (event: React.KeyboardEvent, index: number) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      selectTab((index + 1) % TABS.length, true);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      selectTab((index - 1 + TABS.length) % TABS.length, true);
    } else if (event.key === "Home") {
      event.preventDefault();
      selectTab(0, true);
    } else if (event.key === "End") {
      event.preventDefault();
      selectTab(TABS.length - 1, true);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header
        className="sticky top-0 z-20 border-b backdrop-blur-sm"
        style={{
          borderColor: "var(--color-border)",
          backgroundColor: "color-mix(in srgb, var(--color-surface) 92%, transparent)",
        }}
      >
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5 min-w-0">
            <div
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-sm font-bold"
              style={{
                backgroundColor: "var(--color-brand)",
                color: "var(--color-brand-text)",
              }}
              aria-hidden="true"
            >
              M
            </div>
            <div className="min-w-0">
              <div className="truncate text-sm font-bold tracking-tight">ModelAudit</div>
              <div
                className="hidden truncate text-[11px] sm:block"
                style={{ color: "var(--color-text-muted)" }}
              >
                Power BI Semantic Model Auditor
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span
              className="hidden items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium md:inline-flex"
              style={{
                backgroundColor: "var(--color-good-soft)",
                color: "var(--color-good)",
              }}
            >
              <ShieldCheck size={12} aria-hidden="true" />
              Ephemeral · Zero Rows Saved
            </span>

            {audit && (
              <button
                type="button"
                onClick={() => {
                  setAudit(null);
                  setUploadError(null);
                  setSelectedFinding(null);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium cursor-pointer"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-surface)",
                  color: "var(--color-text)",
                }}
              >
                <Upload size={13} aria-hidden="true" />
                <span className="hidden sm:inline">Audit another file</span>
                <span className="sm:hidden">New</span>
              </button>
            )}

            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {!audit ? (
          <UploadView
            health={health}
            healthError={healthError}
            rules={rules}
            uploading={uploading}
            error={uploadError}
            onFileSelected={handleFileSelected}
          />
        ) : (
          <div className="space-y-6">
            <SummaryHeader audit={audit} />

            <div>
              <div
                role="tablist"
                aria-label="Audit report sections"
                className="ma-tablist"
              >
                {TABS.map((tab, idx) => {
                  const Icon = tab.icon;
                  const selected = activeTab === tab.key;
                  const tabId = `${tabIdPrefix}-tab-${tab.key}`;
                  const countBadge =
                    tab.key === "findings"
                      ? audit.report.findings.length
                      : tab.key === "vertipaq"
                        ? audit.top_columns.length
                        : tab.key === "metadata"
                          ? audit.report.skipped_rules.length
                          : audit.graph.nodes.length;

                  return (
                    <button
                      key={tab.key}
                      ref={(el) => {
                        tabRefs.current[idx] = el;
                      }}
                      id={tabId}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      tabIndex={selected ? 0 : -1}
                      className="ma-tab"
                      onClick={() => selectTab(idx)}
                      onKeyDown={(event) => handleTabKeyDown(event, idx)}
                    >
                      <Icon size={15} aria-hidden="true" />
                      <span>{tab.label}</span>
                      <span
                        className="rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums"
                        style={{
                          backgroundColor: "var(--color-surface-subtle)",
                          color: "var(--color-text-muted)",
                        }}
                      >
                        {countBadge}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="pt-4">
                <div
                  role="tabpanel"
                  aria-labelledby={`${tabIdPrefix}-tab-findings`}
                  hidden={activeTab !== "findings"}
                >
                  <div>
                    <FindingsTable
                      findings={audit.report.findings}
                      onSelectFinding={setSelectedFinding}
                    />
                  </div>
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby={`${tabIdPrefix}-tab-diagram`}
                  hidden={activeTab !== "diagram"}
                >
                  <div>
                    {activeTab === "diagram" && (
                      <Suspense
                        fallback={
                          <div className="surface-card p-10 text-center text-sm" style={{ color: "var(--color-text-muted)" }} role="status">
                            Loading relationship diagram…
                          </div>
                        }
                      >
                        <RelationshipDiagram graph={audit.graph} />
                      </Suspense>
                    )}
                  </div>
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby={`${tabIdPrefix}-tab-vertipaq`}
                  hidden={activeTab !== "vertipaq"}
                >
                  <div>
                    <VertiPaqPanel
                      columns={audit.top_columns}
                      hasVertipaqStats={audit.report.capabilities.has_vertipaq_stats}
                    />
                  </div>
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby={`${tabIdPrefix}-tab-metadata`}
                  hidden={activeTab !== "metadata"}
                >
                  <div>
                    <MetadataPanel report={audit.report} />
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      <footer
        className="border-t px-4 py-4 text-center text-xs sm:px-6"
        style={{
          borderColor: "var(--color-border)",
          color: "var(--color-text-muted)",
        }}
      >
        ModelAudit · Deterministic semantic-model auditing · Uploads are deleted immediately after
        analysis.
      </footer>

      <FindingDialog
        finding={selectedFinding}
        onClose={() => setSelectedFinding(null)}
      />
    </div>
  );
}
