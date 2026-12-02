import { useEffect, type RefObject } from "react";
import { useRouter } from "../router/Router";
import {
  hasRouteAccess,
  NAV_GROUPS,
  STUDIO_ROUTES,
  type NavGroupId,
  type RouteId,
} from "../router/routes";
import { useScope } from "../state/ScopeProvider";

function renderGroupIcon(groupId: NavGroupId) {
  switch (groupId) {
    case "general":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <rect x="3" y="3" width="6" height="6" rx="1.5" stroke="currentColor" strokeWidth="1.7" />
          <rect x="11" y="3" width="6" height="6" rx="1.5" stroke="currentColor" strokeWidth="1.7" />
          <rect x="3" y="11" width="6" height="6" rx="1.5" stroke="currentColor" strokeWidth="1.7" />
          <rect x="11" y="11" width="6" height="6" rx="1.5" stroke="currentColor" strokeWidth="1.7" />
        </svg>
      );
    case "query":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <circle cx="9" cy="9" r="5.5" stroke="currentColor" strokeWidth="1.7" />
          <path d="M13.5 13.5L17 17" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
        </svg>
      );
    case "data":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <ellipse cx="10" cy="5.5" rx="6" ry="2.5" stroke="currentColor" strokeWidth="1.7" />
          <path d="M4 5.5v9c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5v-9" stroke="currentColor" strokeWidth="1.7" />
          <path d="M4 10c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5" stroke="currentColor" strokeWidth="1.7" />
        </svg>
      );
    case "analytics":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <path d="M4 16V10M10 16V5M16 16V8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      );
    case "research":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <path d="M7 3h6M8 3v4.5L4.5 15a1.5 1.5 0 0 0 1.3 2.2h8.4A1.5 1.5 0 0 0 15.5 15L12 7.5V3" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case "admin":
      return (
        <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <path d="M10 2.5l6 2.5v4.5c0 4-2.5 6.8-6 8-3.5-1.2-6-4-6-8V5l6-2.5z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
        </svg>
      );
  }
}

export interface LeftNavProps {
  readonly navId: string;
  readonly isOpen: boolean;
  readonly onClose: () => void;
  readonly toggleButtonRef: RefObject<HTMLButtonElement>;
}

export function LeftNav({
  navId,
  isOpen,
  onClose,
  toggleButtonRef,
}: LeftNavProps) {
  const { pathname, navigate } = useRouter();
  const { authStatus, capabilities } = useScope();

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
        toggleButtonRef.current?.focus();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose, toggleButtonRef]);

  const handleLinkClick = (
    event: React.MouseEvent<HTMLAnchorElement>,
    path: string,
  ) => {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    event.preventDefault();
    navigate(path);
    if (isOpen) {
      onClose();
    }
  };

  return (
    <>
      {isOpen && (
        <div
          className="studio-drawer-backdrop"
          aria-hidden="true"
          onClick={() => {
            onClose();
            toggleButtonRef.current?.focus();
          }}
        />
      )}
      <nav
        id={navId}
        className={`studio-nav${isOpen ? " is-open" : ""}`}
        aria-label="Ana Navigasyon"
        data-testid="studio-left-nav"
      >
        <div className="studio-nav-mobile-header">
          <span className="studio-nav-mobile-title">Modüller</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              onClose();
              toggleButtonRef.current?.focus();
            }}
            aria-label="Gezinme çekmecesini kapat"
          >
            Kapat
          </button>
        </div>

        {NAV_GROUPS.map((group) => {
          const items = STUDIO_ROUTES.filter(
            (r) => r.showInNav && r.group === group.id,
          );
          if (items.length === 0) {
            return null;
          }
          return (
            <div key={group.id} className="studio-nav-group">
              <div className="studio-nav-group-header">
                {renderGroupIcon(group.id)}
                <span>{group.label}</span>
              </div>
              <ul className="studio-nav-list">
                {items.map((route) => {
                  const isActive = pathname === route.path;
                  const permitted = hasRouteAccess(
                    route,
                    authStatus,
                    capabilities,
                  );
                  return (
                    <li key={route.id}>
                      <a
                        href={route.path}
                        className={`studio-nav-link${isActive ? " active" : ""}${
                          !permitted ? " locked" : ""
                        }`}
                        aria-current={isActive ? "page" : undefined}
                        onClick={(e) => handleLinkClick(e, route.path)}
                        data-testid={`nav-link-${route.id as RouteId}`}
                      >
                        <span className="studio-nav-link-label">
                          {route.navLabel}
                        </span>
                        {!permitted && (
                          <span
                            className="nav-lock-badge"
                            aria-label="Yetki gerekli"
                          >
                            Kilitli
                          </span>
                        )}
                      </a>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>
    </>
  );
}
