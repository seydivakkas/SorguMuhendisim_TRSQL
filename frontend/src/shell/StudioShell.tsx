import { useEffect, useRef, type MouseEvent } from "react";
import { RoutePage } from "./RoutePage";
import { matchRoute, ROUTE_GROUPS, STUDIO_ROUTES, type RouteAvailability, type StudioRoute } from "./routes";
import { useRoute } from "./useRoute";

const AVAILABILITY_LABEL: Record<RouteAvailability, string> = {
  live: "Canlı",
  pending_wiring: "Bağlantı bekliyor",
  blocked: "Engelli (sözleşme yok)",
};

function AvailabilityNotice({ route }: { readonly route: StudioRoute }) {
  if (route.availability === "live") {
    return null;
  }
  return (
    <div
      className={`route-notice route-notice--${route.availability}`}
      role="status"
      data-testid="route-availability"
    >
      <strong>{AVAILABILITY_LABEL[route.availability]}:</strong> {route.note}
      {route.changeRequests.length > 0 && (
        <span className="route-notice__cr"> Gerekli değişiklik talebi: {route.changeRequests.join(", ")}.</span>
      )}
    </div>
  );
}

function NotFound({ onHome }: { readonly onHome: () => void }) {
  return (
    <section className="route-not-found" data-testid="route-not-found">
      <p>Bu adreste bir sayfa yok.</p>
      <button type="button" onClick={onHome}>
        Türkçe Sorgu sayfasına dön
      </button>
    </section>
  );
}

/** Studio shell: grouped navigation, one typed route per F11 page, 404 handling. */
export function StudioShell() {
  const { pathname, navigate } = useRoute();
  const route = matchRoute(pathname);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    document.title = route ? `${route.title} · TRSQL Studio` : "Sayfa bulunamadı · TRSQL Studio";
    headingRef.current?.focus();
  }, [route]);

  const onNavClick = (event: MouseEvent<HTMLAnchorElement>, path: string) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) {
      return;
    }
    event.preventDefault();
    navigate(path);
  };

  return (
    <div className="studio">
      <nav className="studio-nav" aria-label="Studio gezinme">
        <p className="studio-nav__brand">TRSQL Studio</p>
        {ROUTE_GROUPS.map((group) => (
          <div key={group} className="studio-nav__group">
            <p className="studio-nav__group-title">{group}</p>
            <ul>
              {STUDIO_ROUTES.filter((r) => r.group === group).map((r) => (
                <li key={r.key}>
                  <a
                    href={r.path}
                    onClick={(e) => onNavClick(e, r.path)}
                    aria-current={route?.key === r.key ? "page" : undefined}
                    data-availability={r.availability}
                  >
                    {r.title}
                    {r.availability !== "live" && (
                      <span className="studio-nav__badge"> ({AVAILABILITY_LABEL[r.availability]})</span>
                    )}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="studio-main">
        <h1 ref={headingRef} tabIndex={-1} className="studio-main__title">
          {route ? route.title : "Sayfa bulunamadı"}
        </h1>
        {route ? (
          <>
            <AvailabilityNotice route={route} />
            <RoutePage route={route} />
          </>
        ) : (
          <NotFound onHome={() => navigate("/workspace")} />
        )}
      </div>
    </div>
  );
}
