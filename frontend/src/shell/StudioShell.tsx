import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useRouter } from "../router/Router";
import { DEFAULT_ROUTE, getNavGroupLabel } from "../router/routes";
import type { ConnectionOption } from "../types/contracts";
import { LeftNav } from "./LeftNav";
import { TopBar, type HealthPillStatus } from "./TopBar";

export interface StudioShellProps {
  readonly connections?: readonly ConnectionOption[];
  readonly healthStatus: HealthPillStatus;
  readonly healthDetail: string;
  readonly onRefreshHealth: () => void;
  readonly children: ReactNode;
}

export function StudioShell({
  connections,
  healthStatus,
  healthDetail,
  onRefreshHealth,
  children,
}: StudioShellProps) {
  const { pathname, route, navigate } = useRouter();
  const [navOpen, setNavOpen] = useState(false);
  const navId = useId();
  const navToggleRef = useRef<HTMLButtonElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const previousPathRef = useRef<string>(pathname);

  useEffect(() => {
    if (previousPathRef.current !== pathname) {
      previousPathRef.current = pathname;
      headingRef.current?.focus();
    }
  }, [pathname]);

  const groupLabel = getNavGroupLabel(route.group);

  return (
    <div className="studio-shell app-shell">
      <a className="skip-link" href="#studio-main-content">
        Ana içeriğe atla
      </a>

      <TopBar
        connections={connections}
        healthStatus={healthStatus}
        healthDetail={healthDetail}
        onRefreshHealth={onRefreshHealth}
        navId={navId}
        navOpen={navOpen}
        onToggleNav={() => setNavOpen((prev) => !prev)}
        navToggleRef={navToggleRef}
      />

      <div className="studio-body">
        <LeftNav
          navId={navId}
          isOpen={navOpen}
          onClose={() => setNavOpen(false)}
          toggleButtonRef={navToggleRef}
        />

        <main id="studio-main-content" className="studio-main" tabIndex={-1}>
          <div className="studio-main-header">
            <div className="studio-breadcrumb" aria-label="İçerik Yolu">
              <a
                href={DEFAULT_ROUTE}
                onClick={(e) => {
                  e.preventDefault();
                  navigate(DEFAULT_ROUTE);
                }}
              >
                TRSQL Studio
              </a>
              {groupLabel && (
                <>
                  <span aria-hidden="true">/</span>
                  <span>{groupLabel}</span>
                </>
              )}
              <span aria-hidden="true">/</span>
              <span aria-current="page">{route.navLabel}</span>
            </div>

            <div className="studio-title-row">
              <h1
                ref={headingRef}
                tabIndex={-1}
                className="page-title"
                data-testid="studio-page-heading"
              >
                {route.title}
              </h1>
              {route.f11Id && (
                <span className="badge info">{route.f11Id}</span>
              )}
            </div>
          </div>

          <div className="studio-content">{children}</div>
        </main>
      </div>
    </div>
  );
}
