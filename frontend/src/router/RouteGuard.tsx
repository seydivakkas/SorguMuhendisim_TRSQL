import type { ReactNode } from "react";
import {
  ForbiddenView,
  LoadingView,
  NotFoundView,
} from "../shell/StatusViews";
import { useScope } from "../state/ScopeProvider";
import { useRouter } from "./Router";
import { DEFAULT_ROUTE, hasRouteAccess } from "./routes";

export interface RouteGuardProps {
  readonly children: ReactNode;
}

export function RouteGuard({ children }: RouteGuardProps) {
  const { route, isNotFound, isForbidden, navigate } = useRouter();
  const { authStatus, capabilities } = useScope();

  if (isNotFound) {
    return (
      <NotFoundView
        pathname={route.path}
        onNavigateHome={() => navigate(DEFAULT_ROUTE)}
      />
    );
  }

  if (isForbidden) {
    return (
      <ForbiddenView
        requiredCapabilities={[]}
        isAuthenticated={authStatus === "authenticated"}
        onNavigateHome={() => navigate(DEFAULT_ROUTE)}
      />
    );
  }

  if (route.requiresAuth) {
    if (authStatus === "loading") {
      return (
        <LoadingView message="Kimlik ve rol yetkileri sunucudan doğrulanıyor…" />
      );
    }
    if (!hasRouteAccess(route, authStatus, capabilities)) {
      return (
        <ForbiddenView
          requiredCapabilities={route.requiredCapabilities}
          isAuthenticated={authStatus === "authenticated"}
          onNavigateHome={() => navigate(DEFAULT_ROUTE)}
        />
      );
    }
  }

  return <>{children}</>;
}
