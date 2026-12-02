import { TrsqlApiError } from "../api/client";
import type { DataSourceKind } from "../types/contracts";

export type ResourceState<T> =
  | { readonly status: "idle" }
  | { readonly status: "loading"; readonly previousData?: T | null }
  | {
      readonly status: "ready";
      readonly data: T;
      readonly source: DataSourceKind;
      readonly revision: string | null;
      readonly fetchedAt: string;
    }
  | {
      readonly status: "empty";
      readonly reason?: string;
      readonly source?: DataSourceKind;
      readonly revision?: string | null;
      readonly fetchedAt?: string;
    }
  | {
      readonly status: "forbidden";
      readonly message: string;
      readonly code?: string | null;
    }
  | {
      readonly status: "unavailable";
      readonly message: string;
      readonly statusCode?: number | null;
      readonly detail?: unknown;
    }
  | {
      readonly status: "error";
      readonly message: string;
      readonly statusCode?: number | null;
      readonly code?: string | null;
      readonly requestId?: string | null;
      readonly retryAfterSeconds?: number | null;
    }
  | {
      readonly status: "stale";
      readonly data: T | null;
      readonly reason: string;
      readonly revision?: string | null;
    };

export function idleState<T>(): ResourceState<T> {
  return { status: "idle" };
}

export function loadingState<T>(
  previousData?: T | null,
): ResourceState<T> {
  return { status: "loading", previousData };
}

export function readyState<T>(
  data: T,
  opts?: {
    readonly source?: DataSourceKind;
    readonly revision?: string | null;
    readonly fetchedAt?: string;
  },
): ResourceState<T> {
  return {
    status: "ready",
    data,
    source: opts?.source ?? "live",
    revision: opts?.revision ?? null,
    fetchedAt: opts?.fetchedAt ?? new Date().toISOString(),
  };
}

export function emptyState<T>(
  reason?: string,
  opts?: {
    readonly source?: DataSourceKind;
    readonly revision?: string | null;
    readonly fetchedAt?: string;
  },
): ResourceState<T> {
  return {
    status: "empty",
    reason,
    source: opts?.source,
    revision: opts?.revision,
    fetchedAt: opts?.fetchedAt,
  };
}

export function forbiddenState<T>(
  message: string,
  code?: string | null,
): ResourceState<T> {
  return { status: "forbidden", message, code };
}

export function unavailableState<T>(
  message: string,
  statusCode?: number | null,
  detail?: unknown,
): ResourceState<T> {
  return { status: "unavailable", message, statusCode, detail };
}

export function errorState<T>(
  message: string,
  opts?: {
    readonly statusCode?: number | null;
    readonly code?: string | null;
    readonly requestId?: string | null;
    readonly retryAfterSeconds?: number | null;
  },
): ResourceState<T> {
  return {
    status: "error",
    message,
    statusCode: opts?.statusCode,
    code: opts?.code,
    requestId: opts?.requestId,
    retryAfterSeconds: opts?.retryAfterSeconds,
  };
}

export function staleState<T>(
  reason: string,
  data: T | null = null,
  revision?: string | null,
): ResourceState<T> {
  return { status: "stale", data, reason, revision };
}

export function mapApiErrorToResourceState<T>(err: unknown): ResourceState<T> {
  if (err instanceof TrsqlApiError) {
    if (err.statusCode === 403) {
      return forbiddenState(err.message, err.code);
    }
    if (err.statusCode === 409) {
      return staleState<T>(err.message, null);
    }
    if (err.statusCode === 503) {
      return unavailableState(err.message, 503, err.body);
    }
    return errorState(err.message, {
      statusCode: err.statusCode,
      code: err.code,
      requestId: err.requestId,
      retryAfterSeconds: err.retryAfterSeconds,
    });
  }
  if (err instanceof Error) {
    return errorState(err.message);
  }
  return errorState("Beklenmeyen bir hata oluştu.");
}
