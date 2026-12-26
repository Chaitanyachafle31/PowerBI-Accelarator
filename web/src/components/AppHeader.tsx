import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Menu, X } from "lucide-react";
import { FEATURE_NAV_ITEMS, type FeatureKey } from "../features";
import { ThemeToggle } from "./ThemeToggle";

interface AppHeaderProps {
  activeFeature: FeatureKey;
  onSelectFeature: (feature: FeatureKey) => void;
  onOpenLogin: () => void;
  hasAudit: boolean;
}

export function AppHeader({
  activeFeature,
  onSelectFeature,
  onOpenLogin,
  hasAudit,
}: AppHeaderProps) {
  const headerRef = useRef<HTMLElement>(null);
  const innerRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLUListElement>(null);
  const menuId = useId();

  const [isWide, setIsWide] = useState(true);
  const [fallbackOpen, setFallbackOpen] = useState(false);
  const lastHeaderWidthRef = useRef(0);
  const supportsPopover =
    typeof HTMLElement !== "undefined" && Object.hasOwn(HTMLElement.prototype, "popover");

  useLayoutEffect(() => {
    const header = headerRef.current;
    const inner = innerRef.current;
    const menu = menuRef.current;
    if (!header || !inner || !menu) return;

    let rafId = 0;

    const measure = (forceInlineCheck: boolean) => {
      const currentWidth = header.clientWidth;
      if (!forceInlineCheck && !header.classList.contains("is-wide")) {
        if (currentWidth <= lastHeaderWidthRef.current) {
          lastHeaderWidthRef.current = currentWidth;
          return;
        }
      }
      lastHeaderWidthRef.current = currentWidth;

      let wasOpen = false;
      if (supportsPopover) {
        try {
          wasOpen = menu.matches(":popover-open");
        } catch {
          wasOpen = false;
        }
      }

      header.classList.add("is-measuring");
      header.classList.add("is-wide");
      if (supportsPopover) {
        menu.removeAttribute("popover");
      }

      const fits = inner.scrollWidth <= inner.clientWidth;

      if (fits) {
        setIsWide(true);
        setFallbackOpen(false);
      } else {
        header.classList.remove("is-wide");
        if (supportsPopover) {
          menu.setAttribute("popover", "auto");
          if (wasOpen) {
            try {
              (menu as HTMLElement & { showPopover?: () => void }).showPopover?.();
            } catch {
              // Ignore if popover cannot reopen during resize.
            }
          }
        }
        setIsWide(false);
      }

      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(() => {
        header.classList.remove("is-measuring");
      });
    };

    measure(true);

    const observer = new ResizeObserver(() => {
      measure(false);
    });
    observer.observe(header);
    observer.observe(menu);

    return () => {
      observer.disconnect();
      cancelAnimationFrame(rafId);
    };
  }, [supportsPopover]);

  useEffect(() => {
    if (!isWide) {
      setFallbackOpen(false);
    }
  }, [isWide]);

  const handleNavClick = (feature: FeatureKey) => {
    onSelectFeature(feature);

    const menu = menuRef.current;
    if (!isWide && menu) {
      if (supportsPopover) {
        try {
          (menu as HTMLElement & { hidePopover?: () => void }).hidePopover?.();
        } catch {
          // Ignore if already closed.
        }
      } else {
        setFallbackOpen(false);
      }
    }
  };

  return (
    <header ref={headerRef} className="site-header is-wide">
      <div ref={innerRef} className="site-header-inner">
        <button
          type="button"
          className="site-brand"
          onClick={() => handleNavClick("home")}
        >
          Power BI Assistant
        </button>

        <nav className="site-nav" aria-label="Primary">
          <button
            type="button"
            className="site-menu-btn"
            aria-controls={menuId}
            aria-expanded={!supportsPopover ? fallbackOpen : undefined}
            popoverTarget={supportsPopover ? menuId : undefined}
            popoverTargetAction={supportsPopover ? "toggle" : undefined}
            onClick={
              !supportsPopover
                ? () => setFallbackOpen((prev) => !prev)
                : undefined
            }
          >
            {fallbackOpen && !supportsPopover ? (
              <X size={16} aria-hidden="true" />
            ) : (
              <Menu size={16} aria-hidden="true" />
            )}
            <span>Menu</span>
          </button>

          <ul
            ref={menuRef}
            id={menuId}
            className={`site-menu${!supportsPopover && !isWide && fallbackOpen ? " is-fallback-open" : ""}`}
          >
            {FEATURE_NAV_ITEMS.map((item) => {
              const isActive = activeFeature === item.key;
              return (
                <li key={item.key}>
                  <button
                    type="button"
                    className="site-nav-link"
                    aria-current={isActive ? "page" : undefined}
                    onClick={() => handleNavClick(item.key)}
                  >
                    <span>{item.label}</span>
                    {!isWide && item.status === "planned" && (
                      <span className="site-nav-badge">Soon</span>
                    )}
                    {!isWide && hasAudit && item.key === "report-analyser" && (
                      <span className="site-nav-dot" aria-hidden="true" />
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="site-header-actions">
          <ThemeToggle compact />
          <button
            type="button"
            className="site-login-btn"
            onClick={onOpenLogin}
          >
            Login
          </button>
        </div>
      </div>
    </header>
  );
}
