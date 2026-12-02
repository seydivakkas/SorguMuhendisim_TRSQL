import { createElement } from "react";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
  type RenderResult,
} from "@testing-library/react";
import { expect } from "vitest";
import App from "../../../App";
import type { StudioMockServer } from "./mockServer";
import { ACTOR_TOKENS, type ActorKey } from "./wireFixtures";

export interface StudioRouteSpec {
  readonly path: string;
  readonly group:
    | "Genel"
    | "Sorgulama"
    | "Veri & Semantik"
    | "Analitik"
    | "Araştırma"
    | "Yönetim";
  readonly headingPattern: RegExp;
}

export const ALL_STUDIO_ROUTES: readonly StudioRouteSpec[] = [
  { path: "/overview", group: "Genel", headingPattern: /Genel Kontrol Paneli/i },
  { path: "/workspace", group: "Sorgulama", headingPattern: /Türkçe SQL Çalışma Alanı|Sorgu/i },
  { path: "/sql", group: "Sorgulama", headingPattern: /SQL Editörü/i },
  { path: "/history", group: "Sorgulama", headingPattern: /Sorgu Geçmişi/i },
  { path: "/connections", group: "Veri & Semantik", headingPattern: /Veritabanı Bağlantıları/i },
  { path: "/schema/graph", group: "Veri & Semantik", headingPattern: /ER|Varlık-İlişki/i },
  { path: "/schema/explorer", group: "Veri & Semantik", headingPattern: /Şema Gezgini/i },
  { path: "/knowledge", group: "Veri & Semantik", headingPattern: /Kurumsal Bilgi Tabanı/i },
  { path: "/metrics-catalog", group: "Veri & Semantik", headingPattern: /KPI ve Metrik Yönetimi/i },
  { path: "/dashboard", group: "Analitik", headingPattern: /Analitik Dashboard|Satış Özeti/i },
  { path: "/benchmark", group: "Araştırma", headingPattern: /Benchmark Laboratuvarı/i },
  { path: "/experiments/compare", group: "Araştırma", headingPattern: /Deney Karşılaştırması/i },
  { path: "/runtime", group: "Yönetim", headingPattern: /Çalışma Zamanı/i },
  { path: "/security", group: "Yönetim", headingPattern: /Güvenlik ve Roller/i },
  { path: "/audit", group: "Yönetim", headingPattern: /Denetim ve Gözlemlenebilirlik/i },
  { path: "/settings", group: "Yönetim", headingPattern: /Ayarlar ve Çevrimdışı Dağıtım/i },
];

export function mountApp(initialPath = "/"): RenderResult {
  window.history.pushState({}, "", initialPath);
  return render(createElement(App));
}

export async function authenticateViaUi(
  actor: ActorKey,
  server: StudioMockServer,
): Promise<void> {
  const tokenInput = screen.getByLabelText(/Bearer Token|Erişim Belirteci/i);
  fireEvent.change(tokenInput, { target: { value: ACTOR_TOKENS[actor] } });

  const submitBtn = screen.queryByRole("button", {
    name: /Oturum Aç|Giriş Yap|Doğrula|Bağlan|Token Uygula/i,
  });
  if (submitBtn) {
    fireEvent.click(submitBtn);
  }

  await waitFor(() => {
    const authCalls = server.requestsMatching("GET", /^\/v2\/auth\/me$/);
    expect(authCalls.length).toBeGreaterThan(0);
    expect(screen.getByText(new RegExp(actor, "i"))).toBeInTheDocument();
  });
}

export async function navigateViaLeftNav(routePath: string): Promise<void> {
  const nav = screen.getByRole("navigation");
  const anchor = nav.querySelector<HTMLAnchorElement>(`a[href="${routePath}"]`);
  if (anchor) {
    fireEvent.click(anchor);
  } else {
    const spec = ALL_STUDIO_ROUTES.find((r) => r.path === routePath);
    const labelBtn = spec
      ? within(nav).getByRole("link", { name: spec.headingPattern })
      : within(nav).getByRole("link", { name: new RegExp(routePath, "i") });
    fireEvent.click(labelBtn);
  }
  await waitFor(() => {
    expect(window.location.pathname).toBe(routePath);
  });
}

export function simulatePopState(routePath: string): void {
  window.history.pushState({}, "", routePath);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function simulateBrowserRefresh(prev: RenderResult): RenderResult {
  const preservedPath = window.location.pathname + window.location.search;
  prev.unmount();
  window.history.replaceState({}, "", preservedPath);
  return render(createElement(App));
}

export function cleanupE2E(server: StudioMockServer | null): void {
  cleanup();
  server?.teardown();
  window.history.replaceState({}, "", "/");
  window.localStorage.clear();
  window.sessionStorage.clear();
}
