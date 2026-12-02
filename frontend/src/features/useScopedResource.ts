import { useCallback, useEffect, useRef, useState } from "react";
import { TrsqlApiError } from "../api/client";
import { useScope } from "../state/ScopeProvider";
import {
  emptyState,
  loadingState,
  mapApiErrorToResourceState,
  readyState,
  type ResourceState,
} from "../state/resourceState";

export function formatMutationError(
  err: unknown,
  onUnauthorized?: () => void,
  fallbackMessage = "İşlem sırasında beklenmeyen bir hata oluştu.",
): string {
  if (err instanceof TrsqlApiError) {
    if (err.statusCode === 401) {
      onUnauthorized?.();
    }
    if (err.isUnknownOutcome) {
      return "Ağ veya zaman aşımı hatası nedeniyle yürütme sonucu bilinmiyor; yinelenen çalıştırma riskine karşı yeniden göndermeyin.";
    }
    return err.message;
  }
  if (err instanceof Error && err.message.trim()) {
    return err.message;
  }
  return fallbackMessage;
}

export function triggerBlobDownload(
  content: string,
  contentType: string,
  filename: string,
): void {
  const blob = new Blob([content], { type: contentType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export interface UseScopedResourceOptions<T> {
  readonly enabled?: boolean;
  readonly isEmpty?: (data: T) => boolean;
}

export interface ScopedResourceResult<T> {
  readonly resource: ResourceState<T>;
  readonly data: T | null;
  readonly errorMessage: string | null;
  readonly refetch: () => void;
  readonly setData: (next: T) => void;
}

export function extractResourceError<T>(state: ResourceState<T>): string | null {
  if (
    state.status === "error" ||
    state.status === "forbidden" ||
    state.status === "unavailable"
  ) {
    return state.message;
  }
  if (state.status === "stale") {
    return state.reason;
  }
  return null;
}

export function useScopedResource<T>(
  resourceKey: string,
  loader: (signal: AbortSignal) => Promise<T>,
  deps: readonly unknown[],
  options: UseScopedResourceOptions<T> = {},
): ScopedResourceResult<T> {
  const { enabled = true, isEmpty } = options;
  const {
    apiBaseUrl,
    token,
    authStatus,
    contextEpoch,
    registerAbort,
    abortResource,
    isCurrentScope,
    logout,
  } = useScope();

  const [resource, setResource] = useState<ResourceState<T>>(() =>
    enabled ? loadingState<T>(null) : emptyState<T>(),
  );
  const [data, setDataState] = useState<T | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;
  const isEmptyRef = useRef(isEmpty);
  isEmptyRef.current = isEmpty;

  const refetch = useCallback(() => {
    setReloadTick((prev) => prev + 1);
  }, []);

  const setData = useCallback((next: T) => {
    setDataState(next);
    if (isEmptyRef.current?.(next)) {
      setResource(emptyState<T>("Kayıt bulunamadı."));
    } else {
      setResource(readyState<T>(next));
    }
  }, []);

  useEffect(() => {
    if (!enabled) {
      abortResource(resourceKey);
      setDataState(null);
      setResource(emptyState<T>());
      return;
    }
    const capturedEpoch = contextEpoch;
    const signal = registerAbort(resourceKey);
    setDataState(null);
    setResource((prev) =>
      loadingState<T>(prev.status === "ready" ? prev.data : null),
    );

    let active = true;
    void loaderRef
      .current(signal)
      .then((loaded) => {
        if (!active || signal.aborted || !isCurrentScope(capturedEpoch)) {
          return;
        }
        setDataState(loaded);
        if (isEmptyRef.current?.(loaded)) {
          setResource(emptyState<T>("Kayıt bulunamadı."));
        } else {
          setResource(readyState<T>(loaded));
        }
      })
      .catch((err: unknown) => {
        if (
          !active ||
          signal.aborted ||
          (err instanceof DOMException && err.name === "AbortError") ||
          !isCurrentScope(capturedEpoch)
        ) {
          return;
        }
        if (err instanceof TrsqlApiError && err.statusCode === 401) {
          logout();
          return;
        }
        setDataState(null);
        setResource(mapApiErrorToResourceState<T>(err));
      });

    return () => {
      active = false;
      abortResource(resourceKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    resourceKey,
    enabled,
    apiBaseUrl,
    token,
    authStatus,
    contextEpoch,
    reloadTick,
    registerAbort,
    abortResource,
    isCurrentScope,
    logout,
    ...deps,
  ]);

  return {
    resource,
    data,
    errorMessage: extractResourceError(resource),
    refetch,
    setData,
  };
}
