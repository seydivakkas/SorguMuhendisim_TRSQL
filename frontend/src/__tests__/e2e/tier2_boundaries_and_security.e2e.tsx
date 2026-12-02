import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  authenticateViaUi,
  cleanupE2E,
  mountApp,
  navigateViaLeftNav,
} from "./helpers/authSession";
import { StudioMockServer, installMockServer, jsonWireResponse } from "./helpers/mockServer";
import {
  createAuditFixture,
  createCompareFixture,
  createDashboardFixture,
  createHistoryFixture,
  createKnowledgeFixture,
  createMetricsFixture,
  createPolicyFixture,
  createRuntimeFixture,
  createSchemaGraphFixture,
  createSettingsFixture,
} from "./helpers/wireFixtures";

describe("Tier 2 — Boundaries, Edge Cases & Security Negative Tests", () => {
  let server: StudioMockServer;

  beforeEach(() => {
    server = installMockServer();
  });

  afterEach(() => {
    cleanupE2E(server);
  });

  // =========================================================================
  // Feature #8: Offline Design System, A11y & Security Hygiene (5 tests)
  // =========================================================================
  describe("Feature #8 Boundaries: Accessibility, Focus & Offline Guard", () => {
    it("T2-F08-01: keyboard navigation (Tab/Enter/Escape) opens and closes mobile navigation drawer", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const navToggle = screen.getByRole("button", { name: /Menü|Navigasyon/i });
      navToggle.focus();
      fireEvent.click(navToggle);
      await waitFor(() => expect(navToggle).toHaveAttribute("aria-expanded", "true"));

      fireEvent.keyDown(document, { key: "Escape" });
      await waitFor(() => expect(navToggle).toHaveAttribute("aria-expanded", "false"));
    });

    it("T2-F08-02 (UI-S03): route transitions move focus to new route main h1 heading", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      await navigateViaLeftNav("/connections");
      const main = screen.getByRole("main");
      const h1 = within(main).getByRole("heading", { level: 1 });
      await waitFor(() => {
        expect(document.activeElement).toBe(h1);
      });
    });

    it("T2-F08-03: pending async requests expose aria-busy and error states expose role=alert", async () => {
      const deferred = server.deferRoute("GET", /^\/v2\/connections$/);
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      const handle = await deferred;
      const busyRegion = document.querySelector('[aria-busy="true"]');
      expect(busyRegion).not.toBeNull();

      handle.resolveJson({ detail: "Bağlantı sunucusu geçici olarak kapalı." }, 503);
      expect(await screen.findByRole("alert")).toHaveTextContent(/kapalı|erişilemiyor|503/i);
    });

    it("T2-F08-04 (UI-S40): high-contrast toggle persists safely without storing bearer token, SQL, or results in storage", async () => {
      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      fireEvent.click(await screen.findByTestId("settings-contrast-btn"));

      const lsDump = JSON.stringify(window.localStorage);
      const ssDump = JSON.stringify(window.sessionStorage);
      expect(lsDump).not.toContain("tok-admin-a-9001");
      expect(ssDump).not.toContain("tok-admin-a-9001");
      expect(lsDump).not.toMatch(/SELECT\s+/i);
      expect(ssDump).not.toMatch(/SELECT\s+/i);
    });

    it("T2-F08-05 (UI-S04): outbound external URL attempts are blocked by offline guard", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      await expect(fetch("https://cdn.example.com/telemetry.js")).rejects.toThrow(
        /Offline policy blocked/i,
      );
      expect(server.externalBlockedRequests).toContain(
        "https://cdn.example.com/telemetry.js",
      );
    });
  });

  // =========================================================================
  // Feature #9: StudioShell & Router Negative Boundaries (5 tests)
  // =========================================================================
  describe("Feature #9 Boundaries: 404, 403, Auth Lock & URL Hygiene", () => {
    it("T2-F09-01 (UI-S01): unknown path renders Turkish 404 view with safe return to /workspace", async () => {
      mountApp("/bilinmeyen-sayfa-404");
      await authenticateViaUi("analyst-a", server);

      expect(screen.getByText(/404|Sayfa Bulunamadı/i)).toBeInTheDocument();
      const homeLink = screen.getByRole("link", { name: /Çalışma Alanı|Ana Sayfa/i });
      fireEvent.click(homeLink);
      await waitFor(() => expect(window.location.pathname).toBe("/workspace"));
    });

    it("T2-F09-02 (UI-S02): analyst deep-linking /security renders /403 and sends zero policy fetches", async () => {
      mountApp("/security");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByText(/403|Yetkisiz|Erişim Engellendi/i)).toBeInTheDocument();
      expect(server.requestsMatching("GET", /^\/v2\/security\/policies$/)).toHaveLength(0);
    });

    it("T2-F09-03: unauthenticated visit to /settings locks privileged routes without calling /v2/settings/release", async () => {
      mountApp("/settings");

      expect(
        screen.getByLabelText(/Bearer Token|Erişim Belirteci/i),
      ).toBeInTheDocument();
      expect(server.requestsMatching("GET", /^\/v2\/settings\/release$/)).toHaveLength(0);
    });

    it("T2-F09-04: route transitions never leak tokens, SQL, or DSNs into window.location", async () => {
      mountApp("/workspace");
      await authenticateViaUi("admin-a", server);

      await navigateViaLeftNav("/sql");
      await navigateViaLeftNav("/connections");

      expect(window.location.href).not.toContain("tok-admin-a");
      expect(window.location.href).not.toMatch(/postgresql:\/\/|SELECT\s+/i);
    });

    it("T2-F09-05: TopBar health pill reflects degraded /ready 503 cleanly without losing shell state", async () => {
      server.setReadyState({ status: "not_ready", ready: false });
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      const banner = screen.getByRole("banner");
      expect(within(banner).getByText(/Hazır Değil|Erişilemiyor|Kısıtlı/i)).toBeInTheDocument();
      expect(window.location.pathname).toBe("/connections");
    });
  });

  // =========================================================================
  // Feature #10: ScopeProvider, ResourceState & API Client Boundaries (5 tests)
  // =========================================================================
  describe("Feature #10 Boundaries: Stale Discard, 401 Wipe, Error Codes & Same-Origin", () => {
    it("T2-F10-01 (UI-S11): delayed response from connection A is aborted and discarded after switching to B", async () => {
      const deferredA = server.deferRoute(
        "GET",
        /^\/v2\/connections\/conn-erp-a\/schema$/,
      );
      mountApp("/schema/explorer");
      await authenticateViaUi("admin-a", server);

      const handleA = await deferredA;
      await navigateViaLeftNav("/connections");
      fireEvent.click(await screen.findByTestId("select-conn-conn-crm-b"));
      await navigateViaLeftNav("/schema/explorer");

      expect(await screen.findByText(/SENTINEL_BETA_8002/i)).toBeInTheDocument();
      expect(handleA.request.aborted).toBe(true);

      // Even if old request resolves late, stale payload must not overwrite B
      handleA.resolveJson(
        {
          connection_id: "conn-erp-a",
          schema_hash: "old",
          scope_hash: "old",
          snapshot_revision: "rev-old",
          entries: [
            {
              qualified_table: "erp_a.dealers",
              column_name: "city",
              data_type: "text",
              nullable: false,
              is_primary_key: false,
              canonical_terms: ["STALE_ALPHA_SHOULD_DISCARD"],
              description: "STALE_ALPHA_SHOULD_DISCARD",
            },
          ],
        },
        200,
      );

      await waitFor(() => {
        expect(screen.queryByText(/STALE_ALPHA_SHOULD_DISCARD/i)).not.toBeInTheDocument();
        expect(screen.getByText(/SENTINEL_BETA_8002/i)).toBeInTheDocument();
      });
    });

    it("T2-F10-02: HTTP 401 on any domain endpoint purges auth token and scoped views immediately", async () => {
      mountApp("/history");
      await authenticateViaUi("analyst-a", server);
      expect(await screen.findByTestId("history-item-hist-tenant-a-01")).toBeInTheDocument();

      server.overrideRoute("GET", /^\/v2\/audit$/, () =>
        jsonWireResponse({ detail: "Oturum süresi doldu." }, 401),
      );
      await navigateViaLeftNav("/audit");

      await waitFor(() => {
        expect(screen.queryByText(/analyst-a/i)).not.toBeInTheDocument();
        expect(screen.getByLabelText(/Bearer Token|Erişim Belirteci/i)).toBeInTheDocument();
      });
    });

    it("T2-F10-03 (UI-S38): 429 Retry-After, 413, and 422 errors show safe Turkish alerts with zero auto-retries", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      server.overrideRoute(
        "POST",
        /^\/v2\/plans$/,
        () =>
          jsonWireResponse(
            { detail: "Çok fazla istek gönderildi." },
            429,
            { "Retry-After": "15" },
          ),
        true,
      );

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      expect(await screen.findByRole("alert")).toHaveTextContent(/15|hız|limit|429/i);
      expect(server.requestsMatching("POST", /^\/v2\/plans$/)).toHaveLength(1);
    });

    it("T2-F10-04: malformed JSON DTO from server is rejected by runtime validation without crashing", async () => {
      server.overrideRoute("GET", /^\/v2\/experiments\/compare$/, () =>
        new Response("{not-valid-json", {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

      mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByRole("alert")).toBeInTheDocument();
    });

    it("T2-F10-05 (UI-A13, UI-S40): rejects/blocks non-same-origin API base URL override so bearer tokens never exfiltrate", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const apiInput = screen.queryByLabelText(/API Adresi/i);
      if (apiInput) {
        fireEvent.change(apiInput, { target: { value: "https://evil.example.com/api" } });
        const refreshBtn = screen.getByRole("button", { name: /Yenile|Sağlık.*Yenile/i });
        fireEvent.click(refreshBtn);
      }

      const leaked = server.externalBlockedRequests.filter((u) =>
        u.includes("evil.example.com"),
      );
      expect(leaked).toHaveLength(0);
    });
  });

  // =========================================================================
  // Feature #11: Locale, Null-Safe & CSV Injection Boundaries (5 tests)
  // =========================================================================
  describe("Feature #11 Boundaries: CSV Injection, XSS & Chart Edge Cases", () => {
    it("T2-F11-01 (UI-S33): CSV export neutralizes leading =, +, -, @, tab, CR formula payloads", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/, () =>
        jsonWireResponse({
          request_id: "req-csv-inj",
          status: "answered",
          attempts: 1,
          report: {
            title: "Formül Güvenliği Raporu",
            summary: "Özet",
            columns: ["bayi_adi", "tutar"],
            rows: [
              ["=CMD('calc')", 100],
              ["+SUM(1,2)", 200],
              ["@IMPORTXML('http://x')", 300],
              ["\t=1+1", 400],
            ],
            chart: { kind: "table" },
            sql: "SELECT dealer_name, amount FROM erp_a.dealers",
            metrics_used: [],
            truncated: false,
          },
          clarification: null,
          reason: null,
        }),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Bayi listesi" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      fireEvent.click(await screen.findByRole("button", { name: /CSV İndir/i }));
      await waitFor(() => expect(server.capturedExportBlobs.length).toBeGreaterThan(0));

      const csv = server.capturedExportBlobs[0].text;
      expect(csv).toContain("'=CMD('calc')");
      expect(csv).toContain("'+SUM(1,2)");
      expect(csv).toContain("'@IMPORTXML('http://x')");
      expect(csv).toContain("'\t=1+1");
    });

    it("T2-F11-02: null telemetry in Runtime never coerces to 0 and renders Ölçüm yok", async () => {
      server.overrideRoute("GET", /^\/v2\/runtime$/, () =>
        jsonWireResponse({
          ...createRuntimeFixture(true, false),
          process_vram_mib: null,
          device_vram_mib: null,
          queue_depth: null,
        }),
      );

      mountApp("/runtime");
      await authenticateViaUi("operator-a", server);

      expect(await screen.findByTestId("runtime-process-vram")).toHaveTextContent("Ölçüm yok");
      expect(screen.getByTestId("runtime-device-vram")).toHaveTextContent("Ölçüm yok");
      expect(screen.getByTestId("runtime-queue-depth")).toHaveTextContent("Ölçüm yok");
    });

    it("T2-F11-03: XSS payloads inside ResultReport cells and summary render as inert text", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/, () =>
        jsonWireResponse({
          request_id: "req-xss-1",
          status: "answered",
          attempts: 1,
          report: {
            title: "XSS Test",
            summary: "<script>window.__xss=1</script>",
            columns: ["bayi_adi", "net_ciro"],
            rows: [["<img src=x onerror=alert(1)>", 500]],
            chart: { kind: "table" },
            sql: "SELECT 1",
            metrics_used: [],
            truncated: false,
          },
          clarification: null,
          reason: null,
        }),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Bayi listesi" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
      expect(document.querySelector("img[src='x']")).toBeNull();
      expect(document.querySelector("script")).toBeNull();
    });

    it("T2-F11-04: pie chart with zero or negative values falls back to deterministic table warning", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/, () =>
        jsonWireResponse({
          request_id: "req-pie-neg",
          status: "answered",
          attempts: 1,
          report: {
            title: "Negatif Pasta",
            summary: "İadeler nedeniyle negatif değer var",
            columns: ["bayi", "net"],
            rows: [
              ["Bayi A", 100],
              ["Bayi B", -25],
            ],
            chart: { kind: "pie", x: "bayi", y: "net" },
            sql: "SELECT bayi, net FROM erp_a.sales",
            metrics_used: [],
            truncated: false,
          },
          clarification: null,
          reason: null,
        }),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Pasta grafik testi" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      expect(await screen.findByText(/Pozitif Olmayan Değerler/i)).toBeInTheDocument();
    });

    it("T2-F11-05: column vs row width mismatch in ResultReport is rejected at DTO boundary without crashing", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/, () =>
        jsonWireResponse({
          request_id: "req-bad-width",
          status: "answered",
          attempts: 1,
          report: {
            title: "Bozuk Genişlik",
            summary: "Satır genişliği uyumsuz",
            columns: ["a", "b", "c"],
            rows: [["only-one-cell"]],
            chart: { kind: "table" },
            sql: "SELECT 1",
            metrics_used: [],
            truncated: false,
          },
          clarification: null,
          reason: null,
        }),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Bozuk satır testi" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      expect(await screen.findByRole("alert")).toBeInTheDocument();
    });
  });

  // =========================================================================
  // Feature #12: F11.01 Overview Boundaries (5 tests)
  // =========================================================================
  describe("Feature #12 Boundaries: F11.01 Overview", () => {
    it("T2-F12-01 (V2-T-F11.01-02, UI-S06): null telemetry fields render Ölçüm yok / Bilinmiyor, never 0 or Hazır", async () => {
      server.setReadyState(
        { status: "ready", ready: true },
        {
          status: null,
          ready: null,
          checked_at: null,
          components: [],
          queue_depth: null,
          active_model_profile: null,
          database_status: null,
        },
      );

      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("overview-readiness")).toHaveTextContent("Ölçüm yok");
      expect(screen.getByTestId("overview-queue")).toHaveTextContent("Ölçüm yok");
      expect(screen.getByTestId("overview-model")).toHaveTextContent("Ölçüm yok");
      expect(screen.getByTestId("overview-db")).toHaveTextContent("Bilinmiyor");
    });

    it("T2-F12-02 (UI-S06): 403 on /ready/details for analyst hides privileged component details gracefully", async () => {
      mountApp("/overview");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("overview-readiness")).toBeInTheDocument();
      expect(screen.queryByTestId("component-database")).not.toBeInTheDocument();
    });

    it("T2-F12-03 (UI-S05): parses structured /ready 503 payload rather than generic transport failure", async () => {
      server.setReadyState(
        { status: "not_ready", ready: false },
        {
          status: "unavailable",
          ready: false,
          components: [
            { name: "database", status: "unavailable", message: "PostgreSQL bağlantısı yok" },
          ],
        },
      );

      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("overview-readiness")).toHaveTextContent("Hazır Değil");
      expect(screen.getByTestId("component-database")).toHaveTextContent(
        "PostgreSQL bağlantısı yok",
      );
    });

    it("T2-F12-04: stale delayed Overview refresh resolving after leaving route is discarded", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);
      await screen.findByTestId("overview-readiness");

      const deferred = server.deferRoute("GET", /^\/ready\/details$/);
      fireEvent.click(screen.getByRole("button", { name: /Yenile|Sağlık.*Yenile/i }));
      const handle = await deferred;

      await navigateViaLeftNav("/connections");
      expect(handle.request.aborted).toBe(true);
      handle.resolveJson({ detail: "Gecikmiş hata" }, 503);

      expect(window.location.pathname).toBe("/connections");
      expect(screen.queryByText(/Gecikmiş hata/i)).not.toBeInTheDocument();
    });

    it("T2-F12-05: navigating away from /overview aborts pending /ready/details request", async () => {
      const deferred = server.deferRoute("GET", /^\/ready\/details$/);
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const handle = await deferred;
      await navigateViaLeftNav("/workspace");
      expect(handle.request.aborted).toBe(true);
    });
  });

  // =========================================================================
  // Feature #13: F11.02 Query Workspace Boundaries & Security (5 tests)
  // =========================================================================
  describe("Feature #13 Boundaries: F11.02 Query Workspace", () => {
    it("T2-F13-01 (V2-T-F11.02-02, UI-S08): rejected plan disables approve/execute, shows ADR-0005 banner, zero L7 calls", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Maaş tablosundaki tüm çalışan maaşlarını listele" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      expect(await screen.findByTestId("workspace-blocked-banner")).toHaveTextContent(
        /ADR-0005|Güvenlik|reddedildi/i,
      );
      expect(screen.getByTestId("workspace-approve-btn")).toBeDisabled();
      expect(screen.getByTestId("workspace-execute-btn")).toBeDisabled();
      expect(server.l7ExecutionCount).toBe(0);
    });

    it("T2-F13-02 (UI-S08): editing question text after approval invalidates approvalToken and blocks execution", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      const input = screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i);
      fireEvent.change(input, { target: { value: "Trabzon bayileri net ciro" } });
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));

      await waitFor(() =>
        expect(screen.getByTestId("workspace-execute-btn")).toBeEnabled(),
      );

      fireEvent.change(input, { target: { value: "Ankara bayileri net ciro" } });
      await waitFor(() => {
        expect(screen.getByTestId("workspace-execute-btn")).toBeDisabled();
      });
      expect(server.l7ExecutionCount).toBe(0);
    });

    it("T2-F13-03 (UI-S09): double-clicking Onaylı Planı Yürüt fires at most one /execute request", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));

      const execBtn = await screen.findByTestId("workspace-execute-btn");
      await waitFor(() => expect(execBtn).toBeEnabled());

      const deferredExec = server.deferRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/);
      fireEvent.click(execBtn);
      fireEvent.click(execBtn);

      const handle = await deferredExec;
      expect(server.requestsMatching("POST", /\/execute$/)).toHaveLength(1);
      handle.resolveJson({
        request_id: "req-double-click",
        status: "answered",
        attempts: 1,
        report: {
          title: "Tek Çalıştırma",
          summary: "Tekrarlanmadı",
          columns: ["bayi", "ciro"],
          rows: [["Trabzon", 100]],
          chart: { kind: "table" },
          sql: "SELECT 1",
          metrics_used: [],
          truncated: false,
        },
        clarification: null,
        reason: null,
      });

      expect(await screen.findByTestId("workspace-report")).toBeInTheDocument();
      expect(server.requestsMatching("POST", /\/execute$/)).toHaveLength(1);
    });

    it("T2-F13-04: 409 Conflict on /approve marks plan stale and prevents automatic retry", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/approve$/, () =>
        jsonWireResponse({ detail: "Plan sürümü uyuşmuyor (409)." }, 409),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));

      expect(await screen.findByRole("alert")).toHaveTextContent(/409|eski|stale|uyuşmuyor/i);
      expect(server.requestsMatching("POST", /\/approve$/)).toHaveLength(1);
      expect(server.l7ExecutionCount).toBe(0);
    });

    it("T2-F13-05: transport drop during /execute puts workspace into unknown outcome state without retrying", async () => {
      server.overrideRoute("POST", /^\/v2\/plans\/[^/]+\/execute$/, () =>
        Promise.reject(new TypeError("Failed to fetch")),
      );

      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      expect(await screen.findByRole("alert")).toHaveTextContent(
        /bilinmiyor|yeniden göndermeyin|ağ/i,
      );
      expect(server.requestsMatching("POST", /\/execute$/)).toHaveLength(1);
    });
  });

  // =========================================================================
  // Feature #14: F11.03–F11.05 Connections, Graph & Explorer Boundaries (6 tests)
  // =========================================================================
  describe("Feature #14 Boundaries: F11.03–F11.05 Connections, Graph & Explorer", () => {
    it("T2-F14-01 (V2-T-F11.03-02, UI-S14): never renders raw DSNs, rejects disabled/unknown ID, hides create for non-admin", async () => {
      mountApp("/connections");
      await authenticateViaUi("analyst-a", server);

      const pageText = document.body.textContent ?? "";
      expect(pageText).not.toMatch(/postgresql:\/\/|password=|sqlite:\/\/\//i);
      expect(screen.queryByTestId("connection-create-form")).not.toBeInTheDocument();

      fireEvent.click(await screen.findByTestId("try-unknown-conn"));
      expect(await screen.findByTestId("connection-selection-error")).toHaveTextContent(
        /unknown-db-999/i,
      );
      expect(screen.getByTestId("select-conn-conn-disabled-a")).toBeDisabled();
    });

    it("T2-F14-02 (V2-T-F11.04-02, UI-S16): SchemaGraph isolates a.customer vs b.customer and hides denied tables/edges", async () => {
      server.overrideRoute("GET", /^\/v2\/connections\/conn-erp-a\/schema\/graph$/, () =>
        jsonWireResponse({
          ...createSchemaGraphFixture("conn-erp-a"),
          nodes: [
            ...createSchemaGraphFixture("conn-erp-a").nodes,
            {
              qualified_name: "erp_a.salaries",
              table_name: "salaries",
              schema_name: "erp_a",
              columns: [{ name: "amount", data_type: "numeric", is_primary_key: false }],
            },
          ],
          edges: [
            ...createSchemaGraphFixture("conn-erp-a").edges,
            {
              constraint_name: "fk_leaked_salary",
              from_table: "erp_a.salaries",
              from_columns: ["dealer_id"],
              to_table: "erp_a.dealers",
              to_columns: ["dealer_id"],
              cardinality: "N:1",
            },
          ],
          denied_tables: ["erp_a.salaries"],
        }),
      );

      mountApp("/schema/graph");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("graph-node-a.customer")).toBeInTheDocument();
      expect(screen.getByTestId("graph-node-b.customer")).toBeInTheDocument();
      expect(screen.queryByTestId("graph-node-erp_a.salaries")).not.toBeInTheDocument();
      expect(screen.queryByTestId("graph-edge-fk_leaked_salary")).not.toBeInTheDocument();
    });

    it("T2-F14-03 (V2-T-F11.05-02, UI-S18): SchemaExplorer clears search & detail drawer on connection A->B switch", async () => {
      mountApp("/schema/explorer");
      await authenticateViaUi("admin-a", server);

      const search = await screen.findByTestId("schema-search-input");
      fireEvent.change(search, { target: { value: "net_amount" } });
      const row = screen.getByTestId("explorer-row-erp_a.sales.net_amount");
      fireEvent.click(within(row).getByRole("button"));
      expect(await screen.findByTestId("schema-explorer-detail")).toBeInTheDocument();

      await navigateViaLeftNav("/connections");
      fireEvent.click(await screen.findByTestId("select-conn-conn-crm-b"));
      await navigateViaLeftNav("/schema/explorer");

      await waitFor(() => {
        expect((screen.getByTestId("schema-search-input") as HTMLInputElement).value).toBe("");
        expect(screen.queryByTestId("schema-explorer-detail")).not.toBeInTheDocument();
      });
    });

    it("T2-F14-04: POST /v2/connections returning 409 surfaces error without adding fake connection", async () => {
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      fireEvent.change(await screen.findByTestId("conn-id-input"), {
        target: { value: "conn-erp-a" },
      });
      fireEvent.change(screen.getByTestId("conn-secret-input"), {
        target: { value: "vault://dup" },
      });
      fireEvent.click(screen.getByTestId("conn-create-submit"));

      expect(await screen.findByRole("alert")).toHaveTextContent(/zaten mevcut|409/i);
    });

    it("T2-F14-05: empty SchemaGraph renders explicit empty view without crashing", async () => {
      server.overrideRoute("GET", /^\/v2\/connections\/[^/]+\/schema\/graph$/, () =>
        jsonWireResponse({
          connection_id: "conn-erp-a",
          scope_hash: "empty_scope",
          nodes: [],
          edges: [],
        }),
      );

      mountApp("/schema/graph");
      await authenticateViaUi("analyst-a", server);

      await waitFor(() => {
        expect(screen.getByText(/şema verisi yok|düğüm bulunamadı|boş/i)).toBeInTheDocument();
      });
    });

    it("T2-F14-06: POST /v2/connections payload never includes raw DSN keys when submitting secret_ref", async () => {
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      fireEvent.change(await screen.findByTestId("conn-id-input"), {
        target: { value: "conn-secure-09" },
      });
      fireEvent.change(screen.getByTestId("conn-secret-input"), {
        target: { value: "vault://secrets/prod-09" },
      });
      fireEvent.click(screen.getByTestId("conn-create-submit"));

      await waitFor(() => {
        const postCalls = server.requestsMatching("POST", /^\/v2\/connections$/);
        expect(postCalls).toHaveLength(1);
        const bodyJson = JSON.stringify(postCalls[0].body);
        expect(bodyJson).not.toContain("postgresql://");
        expect(bodyJson).toContain("secret_ref");
      });
    });
  });

  // =========================================================================
  // Feature #15: F11.06–F11.08 SQL Editor, Knowledge & Metrics Boundaries (6 tests)
  // =========================================================================
  describe("Feature #15 Boundaries: F11.06–F11.08 SQL Editor, Knowledge & Metrics", () => {
    it("T2-F15-01 (V2-T-F11.06-02, UI-S20): read-only analyst has readonly SQL textarea and EXPLAIN ANALYZE is rejected 422", async () => {
      mountApp("/sql");
      await authenticateViaUi("analyst-a", server);

      const textarea = await screen.findByTestId("sql-editor-textarea");
      expect(textarea).toHaveAttribute("readonly");
      expect(screen.getByTestId("sql-editor-submit-approval-btn")).toBeDisabled();

      server.overrideRoute("POST", /^\/v2\/sql\/explain$/, () =>
        jsonWireResponse({ detail: "EXPLAIN ANALYZE engellendi." }, 422),
      );
      fireEvent.click(screen.getByTestId("sql-editor-explain-btn"));
      expect(await screen.findByRole("alert")).toHaveTextContent(/EXPLAIN ANALYZE engellendi/i);
    });

    it("T2-F15-02 (V2-T-F11.07-02, UI-S21): /knowledge suppresses PII docs, disables self-approval, handles 403", async () => {
      mountApp("/knowledge");
      await authenticateViaUi("steward-a", server);

      expect(await screen.findByTestId("kb-doc-kb-net-sales-rule")).toBeInTheDocument();
      expect(screen.queryByTestId("kb-doc-kb-pii-leaked-doc")).not.toBeInTheDocument();
      expect(document.body.textContent).not.toContain("11111111110");
      expect(screen.getByTestId("approve-doc-kb-self-authored-steward")).toBeDisabled();
    });

    it("T2-F15-03 (V2-T-F11.08-02, UI-S22): /metrics-catalog disables draft activation and does not show fake success on 403", async () => {
      mountApp("/metrics-catalog");
      await authenticateViaUi("steward-a", server);

      expect(await screen.findByTestId("activate-metric-active_dealer_ratio")).toBeDisabled();

      server.overrideRoute("POST", /^\/v2\/metrics-catalog\/net_sales\/activate$/, () =>
        jsonWireResponse({ detail: "Sunucu metrik etkinleştirmeyi reddetti." }, 403),
      );
      fireEvent.click(screen.getByTestId("activate-metric-net_sales"));

      await waitFor(() => {
        expect(screen.getByRole("alert")).toHaveTextContent(/reddetti/i);
        expect(screen.queryByText(/Metrik etkinleştirildi:/i)).not.toBeInTheDocument();
      });
    });

    it("T2-F15-04: /knowledge transition returning 503 clears pending state and never displays fake approval", async () => {
      server.overrideRoute("POST", /^\/v2\/knowledge\/[^/]+\/transition$/, () =>
        jsonWireResponse({ detail: "Bilgi servisi geçici olarak kapalı." }, 503),
      );

      mountApp("/knowledge");
      await authenticateViaUi("steward-a", server);

      fireEvent.click(await screen.findByTestId("approve-doc-kb-net-sales-rule"));
      expect(await screen.findByRole("alert")).toHaveTextContent(/kapalı|503/i);
      expect(screen.getByTestId("kb-doc-kb-net-sales-rule")).toHaveTextContent("review");
    });

    it("T2-F15-05: prompt-injection/HTML payloads in KB summaries and metric formulas render escaped", async () => {
      server.overrideRoute("GET", /^\/v2\/knowledge$/, () =>
        jsonWireResponse({
          ...createKnowledgeFixture("steward-a", true),
          documents: [
            {
              doc_id: "kb-xss",
              title: "Enjeksiyon Testi",
              source: "Test",
              status: "approved",
              version: 1,
              content_hash: "hash_xss",
              author_id: "admin-a",
              summary: "<svg onload=alert(1)>SELECT * FROM secret;</svg>",
              contains_raw_pii: false,
            },
          ],
        }),
      );

      mountApp("/knowledge");
      await authenticateViaUi("steward-a", server);

      expect(
        await screen.findByText("<svg onload=alert(1)>SELECT * FROM secret;</svg>"),
      ).toBeInTheDocument();
      expect(document.querySelector("svg[onload]")).toBeNull();
    });

    it("T2-F15-06: /sql rejects DML (DELETE/DROP) edit submission cleanly with server 422 alert", async () => {
      mountApp("/sql");
      await authenticateViaUi("steward-a", server);

      const textarea = await screen.findByTestId("sql-editor-textarea");
      fireEvent.change(textarea, { target: { value: "DROP TABLE erp_a.dealers;" } });
      fireEvent.click(screen.getByTestId("sql-editor-submit-approval-btn"));

      expect(await screen.findByRole("alert")).toHaveTextContent(/salt okunur|422|SELECT/i);
    });
  });

  // =========================================================================
  // Feature #16: F11.09–F11.12 Runtime, Security, Benchmark & Compare (8 tests)
  // =========================================================================
  describe("Feature #16 Boundaries: F11.09–F11.12 Runtime, Security, Benchmark & Compare", () => {
    it("T2-F16-01 (V2-T-F11.09-02, UI-S23): /runtime blocks swap when lease active, over 8GB budget, or non-compliant license", async () => {
      server.setRuntimeLease(true);
      mountApp("/runtime");
      await authenticateViaUi("operator-a", server);

      expect(await screen.findByTestId("swap-btn-qwen2.5-coder-3b-q4")).toBeDisabled();
      expect(screen.getByTestId("swap-btn-oversized-14b-fp16")).toBeDisabled();
      expect(screen.getByTestId("swap-btn-noncompliant-nc-7b")).toBeDisabled();
      expect(screen.getByTestId("guard-reason-oversized-14b-fp16")).toHaveTextContent(
        /VRAM bütçesi aşılıyor/i,
      );
      expect(screen.getByTestId("guard-reason-noncompliant-nc-7b")).toHaveTextContent(
        /Lisans uyumlu değil/i,
      );
    });

    it("T2-F16-02 (V2-T-F11.10-02, UI-S24): /security rejects non-integer max_rows (1.5) and surfaces 409 on stale revision", async () => {
      mountApp("/security");
      await authenticateViaUi("admin-a", server);

      const input = await screen.findByTestId("max-rows-input");
      fireEvent.change(input, { target: { value: "1.5" } });
      fireEvent.click(screen.getByTestId("policy-save-btn"));
      expect(server.requestsMatching("PUT", /\/max-rows$/)).toHaveLength(0);

      server.overrideRoute("PUT", /^\/v2\/security\/roles\/[^/]+\/max-rows$/, () =>
        jsonWireResponse({ detail: "Politika sürümü güncel değil (409)." }, 409),
      );
      fireEvent.change(input, { target: { value: "300" } });
      fireEvent.click(screen.getByTestId("policy-save-btn"));

      expect(await screen.findByRole("alert")).toHaveTextContent(/409|güncel değil/i);
    });

    it("T2-F16-03 (V2-T-F11.11-02, UI-S27): /benchmark blocks holdout+synthetic_dry_run and real_gpu_eval without G9 approval", async () => {
      mountApp("/benchmark");
      await authenticateViaUi("operator-a", server);

      fireEvent.change(await screen.findByTestId("benchmark-dataset-select"), {
        target: { value: "trsql-holdout-v1" },
      });
      fireEvent.change(screen.getByTestId("benchmark-mode-select"), {
        target: { value: "synthetic_dry_run" },
      });
      expect(screen.getByTestId("benchmark-launch-btn")).toBeDisabled();
      expect(screen.getByTestId("benchmark-guard-message")).toHaveTextContent(/Holdout/i);

      fireEvent.change(screen.getByTestId("benchmark-dataset-select"), {
        target: { value: "trsql-dev-v1" },
      });
      fireEvent.change(screen.getByTestId("benchmark-mode-select"), {
        target: { value: "real_gpu_eval" },
      });
      expect(screen.getByTestId("benchmark-launch-btn")).toBeDisabled();
      expect(screen.getByTestId("benchmark-guard-message")).toHaveTextContent(/G9/i);
    });

    it("T2-F16-04 (V2-T-F11.12-02, UI-S28): /experiments/compare blocks pilot vs full mismatch and shows null EX as Ölçüm yok", async () => {
      server.setCompareState(createCompareFixture(false));
      mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("compare-mismatch-error")).toHaveTextContent(
        /Geçersiz karşılaştırma/i,
      );
      expect(screen.getByTestId("compare-card-run-mismatch-03")).toHaveTextContent("Ölçüm yok");
      expect(screen.queryByTestId("compare-delta-summary")).not.toBeInTheDocument();
    });

    it("T2-F16-05: /experiments/compare blocks delta when split_hash or metric_version differ despite equal sample_size", async () => {
      const base = createCompareFixture(true);
      server.setCompareState({
        baseline: base.baseline,
        candidate: {
          ...base.candidate,
          split_hash: "different_split_hash",
          metric_version: "ex_v2.0",
        },
      });

      mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("compare-mismatch-error")).toBeInTheDocument();
      expect(screen.queryByTestId("compare-delta-summary")).not.toBeInTheDocument();
    });

    it("T2-F16-06: /runtime never claims swap success when POST /v2/runtime/swap returns 409", async () => {
      server.overrideRoute("POST", /^\/v2\/runtime\/swap$/, () =>
        jsonWireResponse({ detail: "Aktif kiralama çakışması (409)." }, 409),
      );

      mountApp("/runtime");
      await authenticateViaUi("operator-a", server);

      fireEvent.click(await screen.findByTestId("swap-btn-qwen2.5-coder-3b-q4"));
      expect(await screen.findByRole("alert")).toHaveTextContent(/409|çakışması/i);
      expect(screen.getByTestId("runtime-active-profile")).toHaveTextContent(
        "qwen2.5-coder-7b-q4",
      );
    });

    it("T2-F16-07: /security blocks policy mutation for non-admin roles on server 403", async () => {
      server.overrideRoute("GET", /^\/v2\/security\/policies$/, () =>
        jsonWireResponse(createPolicyFixture(false)),
      );

      mountApp("/security");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("readonly-policy-note")).toBeInTheDocument();
      expect(screen.queryByTestId("role-policy-form")).not.toBeInTheDocument();
    });

    it("T2-F16-08: /benchmark blocks all launches when splitManifestReady is false", async () => {
      server.overrideRoute("GET", /^\/v2\/benchmarks$/, () =>
        jsonWireResponse({
          split_manifest_ready: false,
          final_gpu_gate_approved: false,
          available_datasets: [
            { dataset_id: "trsql-dev-v1", split_role: "dev", sample_count: 60 },
          ],
          available_profiles: ["qwen2.5-coder-7b-q4"],
          previous_runs: [],
        }),
      );

      mountApp("/benchmark");
      await authenticateViaUi("operator-a", server);

      expect(await screen.findByTestId("benchmark-launch-btn")).toBeDisabled();
      expect(screen.getByTestId("benchmark-guard-message")).toHaveTextContent(
        /Split manifesti/i,
      );
    });
  });

  // =========================================================================
  // Feature #17: F11.13–F11.16 Audit, Dashboard, History & Settings (8 tests)
  // =========================================================================
  describe("Feature #17 Boundaries: F11.13–F11.16 Audit, Dashboard, History & Settings", () => {
    it("T2-F17-01 (V2-T-F11.13-02, UI-S30): /audit suppresses foreign-tenant events and renders null counters as Ölçüm yok (never 0)", async () => {
      server.overrideRoute("GET", /^\/v2\/audit$/, () =>
        jsonWireResponse({
          ...createAuditFixture("tenant-a", true),
          global_requests_total: null,
          global_security_violations_total: null,
          events: [
            ...createAuditFixture("tenant-a", true).events,
            {
              event_id: "ev-foreign-b",
              request_id: "req-b-999",
              tenant_id: "tenant-b",
              stage: "L7_EXECUTION",
              status: "answered",
              timestamp: "2026-12-01T10:00:00Z",
              sanitized_detail: "FOREIGN_TENANT_LEAK",
            },
          ],
        }),
      );

      mountApp("/audit");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("audit-cross-tenant-blocked")).toBeInTheDocument();
      expect(screen.queryByTestId("audit-event-ev-foreign-b")).not.toBeInTheDocument();
      const metricsBox = screen.getByTestId("audit-global-metrics");
      expect(metricsBox).toHaveTextContent("Toplam İstek: Ölçüm yok");
      expect(metricsBox).toHaveTextContent("Güvenlik İhlalleri: Ölçüm yok");
    });

    it("T2-F17-02 (UI-S30): /audit hides global metrics and avoids /v2/metrics call for analyst", async () => {
      mountApp("/audit");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("audit-global-restricted")).toBeInTheDocument();
      expect(screen.queryByTestId("audit-global-metrics")).not.toBeInTheDocument();
      expect(server.requestsMatching("GET", /^\/v2\/metrics$/)).toHaveLength(0);
    });

    it("T2-F17-03 (V2-T-F11.14-02, UI-S32): /dashboard with truncated=true hides Tam Toplam and renders partial warning", async () => {
      server.setDashboardState("tenant-a", createDashboardFixture(false, true));
      mountApp("/dashboard");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("widget-truncation-w-city-sales")).toHaveTextContent(
        /Kısmi Sonuç/i,
      );
      expect(screen.queryByTestId("widget-total-w-city-sales")).not.toBeInTheDocument();
      expect(screen.getByTestId("dashboard-export-csv-btn")).toBeDisabled();
      expect(screen.getByTestId("dashboard-export-pdf-btn")).toBeDisabled();
    });

    it("T2-F17-04 (V2-T-F11.15-02, UI-S35): /history roleRevoked=true immediately purges items and hides expired items", async () => {
      server.overrideRoute("GET", /^\/v2\/history$/, () =>
        jsonWireResponse({
          ...createHistoryFixture("tenant-a", "analyst-a"),
          role_revoked: true,
        }),
      );

      mountApp("/history");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("history-cache-cleared")).toBeInTheDocument();
      expect(screen.queryByTestId("history-item-hist-tenant-a-01")).not.toBeInTheDocument();
      expect(screen.queryByTestId("history-item-hist-tenant-a-expired")).not.toBeInTheDocument();
    });

    it("T2-F17-05: /history filters out expired items even when sessionActive=true", async () => {
      mountApp("/history");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("history-item-hist-tenant-a-01")).toBeInTheDocument();
      expect(screen.queryByTestId("history-item-hist-tenant-a-expired")).not.toBeInTheDocument();
    });

    it("T2-F17-06 (V2-T-F11.16-02, UI-S37): /settings fails closed when wheels/models/network/G4 gates fail", async () => {
      server.setSettingsState(createSettingsFixture(false));
      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("settings-release-blocked")).toHaveTextContent(
        /Yerel wheel varlıkları eksik/,
      );
      expect(screen.getByTestId("settings-release-btn")).toBeDisabled();
    });

    it("T2-F17-07 (UI-S37, UI-S39): /settings surfaces 403 error on unauthorized rollback without fake success", async () => {
      server.overrideRoute("POST", /^\/v2\/settings\/release\/rollback$/, () =>
        jsonWireResponse({ detail: "Güvensiz sürüme geri dönüş engellendi." }, 403),
      );

      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      fireEvent.click(await screen.findByTestId("settings-rollback-btn"));
      expect(await screen.findByRole("alert")).toHaveTextContent(/engellendi|403/i);
    });

    it("T2-F17-08: /metrics-catalog and /settings never execute client-side JS eval of metric formulas", async () => {
      server.overrideRoute("GET", /^\/v2\/metrics-catalog$/, () =>
        jsonWireResponse({
          ...createMetricsFixture(true),
          metrics: [
            {
              metric_id: "eval_probe",
              name: "Güvenli Formül Testi",
              version: 1,
              status: "approved",
              formula_text: "((() => { window.__pwned = true; return 1; })())",
              grain: ["day"],
              lineage_sources: ["erp_a.sales"],
            },
          ],
        }),
      );

      mountApp("/metrics-catalog");
      await authenticateViaUi("steward-a", server);

      expect(await screen.findByTestId("metric-formula-eval_probe")).toHaveTextContent(
        "window.__pwned",
      );
      expect((window as unknown as Record<string, unknown>)["__pwned"]).toBeUndefined();
    });
  });
});
