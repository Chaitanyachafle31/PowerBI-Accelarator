import { useEffect } from "react";
import { Moon, Sun } from "lucide-react";

const STORAGE_KEY = "color-scheme";

function getSystemScheme(): "light" | "dark" {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function getRenderedScheme(): "light" | "dark" {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta?.content === "light" || meta?.content === "dark") {
    return meta.content;
  }
  return getSystemScheme();
}

function applySchemeMeta(value: "light" | "dark" | null): void {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = value ?? "light dark";
  }
}

interface ThemeToggleProps {
  compact?: boolean;
}

export function ThemeToggle({ compact = false }: ThemeToggleProps) {
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== STORAGE_KEY) return;
      if (event.newValue === "light" || event.newValue === "dark") {
        applySchemeMeta(event.newValue);
      } else {
        applySchemeMeta(null);
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const handleToggle = () => {
    const current = getRenderedScheme();
    const target: "light" | "dark" = current === "dark" ? "light" : "dark";
    const system = getSystemScheme();

    try {
      if (target === system) {
        // Reverting to system preference removes the override so OS changes resume.
        localStorage.removeItem(STORAGE_KEY);
        applySchemeMeta(null);
      } else {
        localStorage.setItem(STORAGE_KEY, target);
        applySchemeMeta(target);
      }
    } catch {
      // Storage unavailable (e.g. blocked site data): still apply for this session.
      applySchemeMeta(target === system ? null : target);
    }
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      className={
        compact
          ? "inline-flex h-9 w-9 items-center justify-center rounded-lg border cursor-pointer transition-colors"
          : "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium cursor-pointer transition-colors"
      }
      style={{
        borderColor: "var(--color-border)",
        backgroundColor: "var(--color-surface)",
        color: "var(--color-text)",
      }}
      title="Toggle color theme"
    >
      <span className="theme-icon-to-dark">
        <Moon size={compact ? 16 : 14} aria-hidden="true" />
        {!compact && <span className="hidden sm:inline">Dark</span>}
        <span className="sr-only">Switch to dark theme</span>
      </span>
      <span className="theme-icon-to-light">
        <Sun size={compact ? 16 : 14} aria-hidden="true" />
        {!compact && <span className="hidden sm:inline">Light</span>}
        <span className="sr-only">Switch to light theme</span>
      </span>
    </button>
  );
}
