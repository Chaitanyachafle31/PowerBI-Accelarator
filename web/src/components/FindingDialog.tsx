import { useEffect, useId, useRef, useState } from "react";
import { Check, Copy, X } from "lucide-react";
import type { Finding } from "../types";
import { severityClass } from "../format";

interface FindingDialogProps {
  finding: Finding | null;
  onClose: () => void;
}

export function FindingDialog({ finding, onClose }: FindingDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (finding) {
      if (!dialog.open) {
        dialog.showModal();
      }
      setCopied(false);
    } else if (dialog.open) {
      dialog.close();
    }
  }, [finding]);

  // Fallback light-dismiss for browsers without native <dialog closedby="any">.
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if ("closedBy" in HTMLDialogElement.prototype) return;

    let pressedOutside = false;
    const isOutside = (event: PointerEvent) => {
      const rect = dialog.getBoundingClientRect();
      return (
        event.clientX < rect.left ||
        event.clientX > rect.right ||
        event.clientY < rect.top ||
        event.clientY > rect.bottom
      );
    };

    const onDown = (event: PointerEvent) => {
      pressedOutside = isOutside(event);
    };
    const onUp = (event: PointerEvent) => {
      if (pressedOutside && isOutside(event)) {
        dialog.close();
      }
      pressedOutside = false;
    };

    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, []);

  const handleNativeClose = () => {
    const dialog = dialogRef.current;
    if (dialog) {
      dialog.returnValue = "";
    }
    onClose();
  };

  const evidenceJson = finding ? JSON.stringify(finding.evidence, null, 2) : "{}";

  const handleCopyEvidence = async () => {
    try {
      await navigator.clipboard.writeText(evidenceJson);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="ma-dialog"
      aria-labelledby={titleId}
      onClose={handleNativeClose}
      {...({ closedby: "any" } as Record<string, string>)}
    >
      {finding && (
        <>
          <div
            className="flex items-start justify-between gap-4 border-b px-5 py-4"
            style={{ borderColor: "var(--color-border)" }}
          >
            <div className="min-w-0">
              <div className="mb-1.5 flex flex-wrap items-center gap-2">
                <span className={`sev-badge ${severityClass(finding.severity)}`}>
                  {finding.severity_label}
                </span>
                <span
                  className="rounded-md px-2 py-0.5 text-xs font-medium"
                  style={{
                    backgroundColor: "var(--color-surface-subtle)",
                    color: "var(--color-text-muted)",
                  }}
                >
                  {finding.category}
                </span>
                <code
                  className="text-xs font-semibold"
                  style={{ color: "var(--color-text-muted)" }}
                >
                  {finding.rule_id}
                </code>
              </div>
              <h1 id={titleId} className="m-0 text-lg font-semibold leading-snug">
                {finding.rule_name}
              </h1>
            </div>

            <form method="dialog">
              <button
                type="submit"
                aria-label="Close finding details"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border cursor-pointer"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-surface)",
                  color: "var(--color-text-muted)",
                }}
              >
                <X size={16} aria-hidden="true" />
              </button>
            </form>
          </div>

          <div className="space-y-4 overflow-y-auto px-5 py-4">
            <section>
              <div
                className="mb-1 text-xs font-semibold uppercase tracking-wider"
                style={{ color: "var(--color-text-muted)" }}
              >
                Affected Object ({finding.object_type})
              </div>
              <div
                className="surface-subtle px-3 py-2 font-mono text-xs break-all"
                style={{ color: "var(--color-text)" }}
              >
                {finding.object_ref}
              </div>
            </section>

            <section>
              <div
                className="mb-1 text-xs font-semibold uppercase tracking-wider"
                style={{ color: "var(--color-text-muted)" }}
              >
                Finding
              </div>
              <p className="m-0 text-sm leading-relaxed">{finding.message}</p>
            </section>

            <section>
              <div
                className="mb-1 text-xs font-semibold uppercase tracking-wider"
                style={{ color: "var(--color-text-muted)" }}
              >
                Recommended Fix
              </div>
              <div
                className="rounded-lg border px-3.5 py-2.5 text-sm leading-relaxed"
                style={{
                  backgroundColor: "var(--color-brand-soft)",
                  borderColor: "color-mix(in srgb, var(--color-brand) 30%, transparent)",
                }}
              >
                {finding.recommendation}
              </div>
            </section>

            <section>
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <div
                  className="text-xs font-semibold uppercase tracking-wider"
                  style={{ color: "var(--color-text-muted)" }}
                >
                  Evidence (Deterministic Payload)
                </div>
                <button
                  type="button"
                  onClick={handleCopyEvidence}
                  className="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium cursor-pointer"
                  style={{
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-surface)",
                    color: "var(--color-text)",
                  }}
                >
                  {copied ? (
                    <>
                      <Check size={12} aria-hidden="true" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy size={12} aria-hidden="true" />
                      Copy JSON
                    </>
                  )}
                </button>
              </div>
              <pre
                className="m-0 max-h-64 overflow-auto rounded-lg border p-3 text-xs leading-relaxed"
                style={{
                  backgroundColor: "var(--color-surface-subtle)",
                  borderColor: "var(--color-border)",
                  color: "var(--color-text)",
                }}
              >
                <code>{evidenceJson}</code>
              </pre>
            </section>
          </div>

          <div
            className="flex justify-end border-t px-5 py-3"
            style={{ borderColor: "var(--color-border)" }}
          >
            <form method="dialog">
              <button
                type="submit"
                className="rounded-lg px-4 py-2 text-sm font-medium cursor-pointer"
                style={{
                  backgroundColor: "var(--color-brand)",
                  color: "var(--color-brand-text)",
                }}
              >
                Close
              </button>
            </form>
          </div>
        </>
      )}
    </dialog>
  );
}
