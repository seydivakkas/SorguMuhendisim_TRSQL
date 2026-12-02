import {
  extractHealthViewFromError,
  fetchReadyDetails,
  fetchReadyWithStatus,
  TrsqlApiError,
} from "../api/client";
import { Overview } from "../pages/Overview";
import { useScope } from "../state/ScopeProvider";
import type { HealthView } from "../types/contracts";
import { useScopedResource } from "./useScopedResource";

export function OverviewFeature() {
  const { apiBaseUrl, token, authStatus, actor } = useScope();

  const canReadDetails =
    authStatus === "authenticated" &&
    Boolean(
      actor &&
        (actor.roles.includes("admin") ||
          actor.roles.includes("operator") ||
          actor.capabilities.includes("overview:details") ||
          actor.capabilities.includes("health:details")),
    );

  const { resource, data, errorMessage, refetch } = useScopedResource<HealthView>(
    "overview-readiness",
    async (signal) => {
      if (canReadDetails) {
        try {
          return await fetchReadyDetails(apiBaseUrl, token, signal);
        } catch (err) {
          const parsed503 = extractHealthViewFromError(err);
          if (parsed503) {
            return parsed503;
          }
          if (!(err instanceof TrsqlApiError) || err.statusCode !== 403) {
            throw err;
          }
        }
      }
      const { httpStatus, readiness } = await fetchReadyWithStatus(
        apiBaseUrl,
        signal,
      );
      return {
        status: httpStatus === 200 && readiness.ready ? "ok" : "unavailable",
        ready: readiness.ready,
        components: [],
        queueDepth: null,
        activeModelProfile: null,
        databaseStatus: readiness.ready ? "ok" : "unavailable",
        checkedAt: null,
      };
    },
    [canReadDetails],
  );

  return (
    <div data-testid="feature-overview">
      {errorMessage && (
        <p role="alert" data-testid="overview-error-alert">
          {errorMessage}
        </p>
      )}
      <Overview
        health={data}
        loading={resource.status === "loading"}
        onRefresh={refetch}
      />
    </div>
  );
}
