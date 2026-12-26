import { useEffect, useId, useRef } from "react";
import { ShieldCheck, X } from "lucide-react";

interface LoginDialogProps {
  open: boolean;
  onClose: () => void;
}

export function LoginDialog({ open, onClose }: LoginDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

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

  return (
    <dialog
      ref={dialogRef}
      className="ma-dialog"
      style={{ inlineSize: "min(28rem, calc(100vw - 2rem))" }}
      aria-labelledby={titleId}
      onClose={handleNativeClose}
      {...({ closedby: "any" } as Record<string, string>)}
    >
      <div
        className="flex items-start justify-between gap-4 border-b px-5 py-4"
        style={{ borderColor: "var(--color-border)" }}
      >
        <div className="flex items-center gap-2.5">
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg"
            style={{
              backgroundColor: "var(--color-nav-active-bg)",
              color: "var(--color-nav-active-text)",
            }}
          >
            <ShieldCheck size={18} aria-hidden="true" />
          </div>
          <div>
            <h1 id={titleId} className="m-0 text-base font-semibold leading-snug">
              Local Workspace Mode
            </h1>
            <p className="m-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
              Sign-in not required yet
            </p>
          </div>
        </div>

        <form method="dialog">
          <button
            type="submit"
            aria-label="Close login dialog"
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

      <div className="space-y-3 px-5 py-4 text-sm leading-relaxed">
        <p className="m-0">
          <strong>Power BI Assistant</strong> is currently running in local ephemeral mode. No
          account is needed to upload, audit, visualize, or export reports.
        </p>
        <p className="m-0 text-xs" style={{ color: "var(--color-text-muted)" }}>
          Uploaded <code>.pbix</code> and <code>.pbit</code> files are analyzed in memory/temp
          storage and deleted immediately after each request. Accounts and saved history are
          planned for a later cloud-hosted phase.
        </p>
      </div>

      <div
        className="flex justify-end border-t px-5 py-3"
        style={{ borderColor: "var(--color-border)" }}
      >
        <form method="dialog">
          <button
            type="submit"
            className="site-login-btn"
          >
            Got it
          </button>
        </form>
      </div>
    </dialog>
  );
}
