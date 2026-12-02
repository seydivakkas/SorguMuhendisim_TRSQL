import type { ReactNode } from "react";
import type { ResourceState } from "../state/resourceState";

export interface LoadingViewProps {
  readonly message?: string;
}

export function LoadingView({
  message = "Veriler yükleniyor…",
}: LoadingViewProps) {
  return (
    <section
      className="status-view status-loading"
      role="status"
      aria-busy="true"
      aria-live="polite"
      data-testid="status-loading"
    >
      <span className="status-indicator" aria-hidden="true">
        ⏳
      </span>
      <div className="status-content">
        <h2 className="status-title">Yükleniyor</h2>
        <p className="status-message">{message}</p>
      </div>
    </section>
  );
}

export interface EmptyViewProps {
  readonly title?: string;
  readonly message?: string;
  readonly actionLabel?: string;
  readonly onAction?: () => void;
}

export function EmptyView({
  title = "Kayıt Bulunamadı",
  message = "Bu görünüm için görüntülenecek veri bulunmuyor.",
  actionLabel,
  onAction,
}: EmptyViewProps) {
  return (
    <section
      className="status-view status-empty"
      role="region"
      aria-label={title}
      data-testid="status-empty"
    >
      <span className="status-indicator" aria-hidden="true">
        ○
      </span>
      <div className="status-content">
        <h2 className="status-title">{title}</h2>
        <p className="status-message">{message}</p>
        {actionLabel && onAction && (
          <button type="button" className="btn btn-sm" onClick={onAction}>
            {actionLabel}
          </button>
        )}
      </div>
    </section>
  );
}

export interface ForbiddenViewProps {
  readonly requiredCapabilities?: readonly string[];
  readonly isAuthenticated?: boolean;
  readonly onNavigateHome?: () => void;
}

export function ForbiddenView({
  requiredCapabilities = [],
  isAuthenticated = false,
  onNavigateHome,
}: ForbiddenViewProps) {
  return (
    <section
      className="status-view status-forbidden"
      role="region"
      aria-label="Erişim Reddedildi (403)"
      data-testid="status-forbidden"
    >
      <div className="status-header">
        <span className="badge danger">403 · Erişim Reddedildi</span>
      </div>
      <h2 className="status-title">Bu Sayfaya Erişim Yetkiniz Yok</h2>
      <p className="status-message">
        {!isAuthenticated
          ? "Bu yönetim veya analiz modülünü görüntülemek için üst çubuktan geçerli bir Bearer Token ile kimlik doğrulamanız gerekir."
          : "Mevcut rolünüz bu sayfa için gerekli sunucu yetkisine sahip değil. Yetki kontrolleri sunucu tarafında uygulanır."}
      </p>
      {requiredCapabilities.length > 0 && (
        <p className="muted-note">
          Gerekli yetki kapsamı: <code>{requiredCapabilities.join(", ")}</code>
        </p>
      )}
      {onNavigateHome && (
        <div className="status-actions">
          <a
            href="/workspace"
            className="btn btn-primary btn-sm"
            onClick={(e) => {
              e.preventDefault();
              onNavigateHome();
            }}
            data-testid="forbidden-home-btn"
          >
            Çalışma Alanına Dön
          </a>
        </div>
      )}
    </section>
  );
}

export interface NotFoundViewProps {
  readonly pathname?: string;
  readonly onNavigateHome?: () => void;
}

export function NotFoundView({
  pathname,
  onNavigateHome,
}: NotFoundViewProps) {
  return (
    <section
      className="status-view status-not-found"
      role="region"
      aria-label="Sayfa Bulunamadı (404)"
      data-testid="status-not-found"
    >
      <div className="status-header">
        <span className="badge warn">Kayıtlı Rota Dışı</span>
      </div>
      <h2 className="status-title">İstenen Adres Bulunamadı</h2>
      <p className="status-message">
        {pathname && pathname !== "/404"
          ? `"${pathname}" adresi TRSQL Studio yönlendirme tablosunda tanımlı değil.`
          : "İstenen adres TRSQL Studio yönlendirme tablosunda tanımlı değil."}
      </p>
      {onNavigateHome && (
        <div className="status-actions">
          <a
            href="/workspace"
            className="btn btn-primary btn-sm"
            onClick={(e) => {
              e.preventDefault();
              onNavigateHome();
            }}
            data-testid="not-found-home-btn"
          >
            Çalışma Alanına Dön
          </a>
        </div>
      )}
    </section>
  );
}

export interface UnavailableViewProps {
  readonly title?: string;
  readonly message: string;
  readonly statusCode?: number | null;
  readonly onRetry?: () => void;
}

export function UnavailableView({
  title = "Servis Geçici Olarak Hazır Değil",
  message,
  statusCode = 503,
  onRetry,
}: UnavailableViewProps) {
  return (
    <section
      className="status-view status-unavailable"
      role="status"
      aria-live="polite"
      data-testid="status-unavailable"
    >
      <div className="status-header">
        <span className="badge warn">
          {statusCode ?? 503} · Hazır Değil
        </span>
      </div>
      <h2 className="status-title">{title}</h2>
      <p className="status-message">{message}</p>
      {onRetry && (
        <div className="status-actions">
          <button type="button" className="btn btn-sm" onClick={onRetry}>
            Durumu Yeniden Kontrol Et
          </button>
        </div>
      )}
    </section>
  );
}

export interface ErrorViewProps {
  readonly title?: string;
  readonly message: string;
  readonly code?: string | null;
  readonly requestId?: string | null;
  readonly retryAfterSeconds?: number | null;
  readonly onRetry?: () => void;
}

export function ErrorView({
  title = "İşlem Tamamlanamadı",
  message,
  code,
  requestId,
  retryAfterSeconds,
  onRetry,
}: ErrorViewProps) {
  return (
    <section
      className="status-view status-error"
      role="alert"
      data-testid="status-error"
    >
      <div className="status-header">
        <span className="badge danger">Hata{code ? ` · ${code}` : ""}</span>
        {requestId && (
          <span className="badge">İstek: {requestId.slice(0, 12)}</span>
        )}
      </div>
      <h2 className="status-title">{title}</h2>
      <p className="status-message">{message}</p>
      {retryAfterSeconds !== null && retryAfterSeconds !== undefined && (
        <p className="muted-note">
          Önerilen bekleme süresi: {retryAfterSeconds} saniye.
        </p>
      )}
      {onRetry && (
        <div className="status-actions">
          <button type="button" className="btn btn-sm" onClick={onRetry}>
            Yeniden Dene
          </button>
        </div>
      )}
    </section>
  );
}

export interface UnknownOutcomeViewProps {
  readonly message: string;
  readonly onRefresh?: () => void;
}

export function UnknownOutcomeView({
  message,
  onRefresh,
}: UnknownOutcomeViewProps) {
  return (
    <section
      className="status-view status-unknown"
      role="alert"
      data-testid="status-unknown-outcome"
    >
      <div className="status-header">
        <span className="badge warn">Bilinmeyen İşlem Sonucu</span>
      </div>
      <h2 className="status-title">Bağlantı İşlem Sırasında Kesildi</h2>
      <p className="status-message">{message}</p>
      {onRefresh && (
        <div className="status-actions">
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onRefresh}
          >
            Sunucu Durumunu Yenile
          </button>
        </div>
      )}
    </section>
  );
}

export interface StaleViewProps {
  readonly reason: string;
  readonly onRefresh?: () => void;
}

export function StaleView({ reason, onRefresh }: StaleViewProps) {
  return (
    <section
      className="status-view status-stale"
      role="status"
      aria-live="polite"
      data-testid="status-stale"
    >
      <div className="status-header">
        <span className="badge warn">Kapsam / Sürüm Eski (Stale)</span>
      </div>
      <h2 className="status-title">Güncel Durum Yenilenmeli</h2>
      <p className="status-message">{reason}</p>
      {onRefresh && (
        <div className="status-actions">
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onRefresh}
          >
            Veriyi Yenile
          </button>
        </div>
      )}
    </section>
  );
}

export interface ResourceStateBoundaryProps<T> {
  readonly state: ResourceState<T>;
  readonly onRetry?: () => void;
  readonly emptyTitle?: string;
  readonly emptyMessage?: string;
  readonly unavailableTitle?: string;
  readonly children: (data: T) => ReactNode;
}

export function ResourceStateBoundary<T>({
  state,
  onRetry,
  emptyTitle,
  emptyMessage,
  unavailableTitle,
  children,
}: ResourceStateBoundaryProps<T>) {
  switch (state.status) {
    case "idle":
      return (
        <EmptyView
          title={emptyTitle ?? "Hazır"}
          message={emptyMessage ?? "Veri bekleniyor."}
        />
      );
    case "loading":
      return <LoadingView />;
    case "empty":
      return (
        <EmptyView
          title={emptyTitle}
          message={state.reason ?? emptyMessage}
          actionLabel={onRetry ? "Yenile" : undefined}
          onAction={onRetry}
        />
      );
    case "forbidden":
      return (
        <ForbiddenView
          isAuthenticated={true}
          requiredCapabilities={state.code ? [state.code] : []}
        />
      );
    case "unavailable":
      return (
        <UnavailableView
          title={unavailableTitle}
          message={state.message}
          statusCode={state.statusCode}
          onRetry={onRetry}
        />
      );
    case "error":
      return (
        <ErrorView
          message={state.message}
          code={state.code}
          requestId={state.requestId}
          retryAfterSeconds={state.retryAfterSeconds}
          onRetry={onRetry}
        />
      );
    case "stale":
      return <StaleView reason={state.reason} onRefresh={onRetry} />;
    case "ready":
      return <>{children(state.data)}</>;
  }
}
