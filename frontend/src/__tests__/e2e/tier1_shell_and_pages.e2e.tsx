import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  ALL_STUDIO_ROUTES,
  authenticateViaUi,
  cleanupE2E,
  mountApp,
  navigateViaLeftNav,
  simulateBrowserRefresh,
  simulatePopState,
} from "./helpers/authSession";
import { StudioMockServer, installMockServer, jsonWireResponse } from "./helpers/mockServer";
import {
  FIXED_CLOCK_ISO,
  createSchemaFixture,
} from "./helpers/wireFixtures";

describe("Tier 1 — StudioShell, Core Infrastructure & F11.01–F11.16 Core Features", () => {
  let server: StudioMockServer;

  beforeEach(() => {
    server = installMockServer();
  });

  afterEach(() => {
    cleanupE2E(server);
  });

  // =========================================================================
  // Feature #8: Offline Design System, Responsive & High-Contrast CSS (5 tests)
  // =========================================================================
  describe("Feature #8: Offline Design System, Responsive & High-Contrast CSS", () => {
    it("T1-F08-01: renders offline-only shell with zero external network or CDN requests", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(screen.getByRole("banner")).toBeInTheDocument();
      expect(screen.getByRole("navigation")).toBeInTheDocument();
      expect(screen.getByRole("main")).toBeInTheDocument();
      expect(server.externalBlockedRequests).toHaveLength(0);
    });

    it("T1-F08-02: toggles high-contrast theme mode from TopBar or Settings onto shell root", async () => {
      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      const contrastBtn = await screen.findByTestId("settings-contrast-btn");
      expect(contrastBtn).toHaveAttribute("aria-pressed", "false");
      fireEvent.click(contrastBtn);

      await waitFor(() => {
        expect(contrastBtn).toHaveAttribute("aria-pressed", "true");
        const themedRoot = document.querySelector(
          '.high-contrast, [data-theme="high-contrast"]',
        );
        expect(themedRoot).not.toBeNull();
      });
    });

    it("T1-F08-03: renders semantic landmarks, single main h1 per route, and explicit form labels", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      const main = screen.getByRole("main");
      const h1List = within(main).getAllByRole("heading", { level: 1 });
      expect(h1List).toHaveLength(1);

      expect(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
      ).toBeInTheDocument();
    });

    it("T1-F08-04: renders responsive navigation toggle with aria-expanded state", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const navToggle = screen.getByRole("button", {
        name: /Menü|Navigasyon/i,
      });
      const initialExpanded = navToggle.getAttribute("aria-expanded");
      fireEvent.click(navToggle);

      await waitFor(() => {
        expect(navToggle.getAttribute("aria-expanded")).not.toBe(initialExpanded);
      });
    });

    it("T1-F08-05: wraps wide result tables inside isolated scroll containers with non-color status badges", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      const input = screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i);
      fireEvent.change(input, {
        target: { value: "Trabzon bayileri net ciro listesi" },
      });
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      const approveBtn = await screen.findByTestId("workspace-approve-btn");
      await waitFor(() => expect(approveBtn).toBeEnabled());
      fireEvent.click(approveBtn);

      const execBtn = await screen.findByTestId("workspace-execute-btn");
      await waitFor(() => expect(execBtn).toBeEnabled());
      fireEvent.click(execBtn);

      const table = await screen.findByRole("table");
      expect(table.closest(".table-wrap")).not.toBeNull();
      expect(screen.getByText(/Deterministik Özet/i)).toBeInTheDocument();
    });
  });

  // =========================================================================
  // Feature #9: StudioShell & Typed History API Router (5 tests)
  // =========================================================================
  describe("Feature #9: StudioShell & Typed History API Router", () => {
    it("T1-F09-01: root / normalizes to /workspace inside StudioShell", async () => {
      mountApp("/");
      await waitFor(() => {
        expect(window.location.pathname).toBe("/workspace");
      });
      expect(screen.getByRole("navigation")).toBeInTheDocument();
    });

    it("T1-F09-02: reaches all 16 F11 routes via 6-group LeftNav and updates pathname", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const nav = screen.getByRole("navigation");
      for (const group of [
        "Genel",
        "Sorgulama",
        "Veri & Semantik",
        "Analitik",
        "Araştırma",
        "Yönetim",
      ]) {
        expect(within(nav).getByText(group)).toBeInTheDocument();
      }

      for (const route of ALL_STUDIO_ROUTES) {
        await navigateViaLeftNav(route.path);
        const main = screen.getByRole("main");
        expect(within(main).getByRole("heading", { level: 1 })).toHaveTextContent(
          route.headingPattern,
        );
      }
    });

    it("T1-F09-03: direct deep-link URL renders target route without resetting to /workspace", async () => {
      mountApp("/schema/explorer");
      await authenticateViaUi("analyst-a", server);

      expect(window.location.pathname).toBe("/schema/explorer");
      expect(await screen.findByTestId("schema-explorer-list")).toBeInTheDocument();
    });

    it("T1-F09-04: browser popstate back/forward updates active route and loads target data", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      await navigateViaLeftNav("/connections");
      expect(await screen.findByTestId("connection-list")).toBeInTheDocument();

      simulatePopState("/overview");
      await waitFor(() => {
        expect(window.location.pathname).toBe("/overview");
        expect(screen.getByTestId("overview-readiness")).toBeInTheDocument();
      });
    });

    it("T1-F09-05: simulated browser refresh preserves deep route resolution", async () => {
      const rendered = mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);
      expect(await screen.findByTestId("compare-delta-summary")).toBeInTheDocument();

      simulateBrowserRefresh(rendered);
      expect(window.location.pathname).toBe("/experiments/compare");
      await authenticateViaUi("analyst-a", server);
      expect(await screen.findByTestId("compare-delta-summary")).toBeInTheDocument();
    });
  });

  // =========================================================================
  // Feature #10: ScopeProvider, ResourceState<T> & api/client.ts (5 tests)
  // =========================================================================
  describe("Feature #10: ScopeProvider, ResourceState<T> & api/client.ts", () => {
    it("T1-F10-01: token entry queries /v2/auth/me and attaches Bearer header to subsequent calls", async () => {
      mountApp("/overview");
      await authenticateViaUi("operator-a", server);

      const authReq = server.requestsMatching("GET", /^\/v2\/auth\/me$/)[0];
      expect(authReq.headers["authorization"]).toBe("Bearer tok-operator-a-9002");

      const detailsReq = server.requestsMatching("GET", /^\/ready\/details$/).at(-1);
      expect(detailsReq?.headers["authorization"]).toBe("Bearer tok-operator-a-9002");
    });

    it("T1-F10-02: translates snake_case wire DTOs into camelCase UI views across loading -> ready", async () => {
      mountApp("/schema/graph");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("graph-node-erp_a.dealers")).toBeInTheDocument();
      expect(screen.getByTestId("graph-edge-fk_sales_dealer_composite")).toHaveTextContent(
        "[N:1]",
      );
    });

    it("T1-F10-03: renders explicit Turkish empty ResourceState when server returns empty collection", async () => {
      server.overrideRoute("GET", /^\/v2\/connections\/[^/]+\/schema$/, () =>
        jsonWireResponse({
          connection_id: "conn-erp-a",
          schema_hash: "empty_hash",
          scope_hash: "empty_scope",
          snapshot_revision: "rev-0",
          entries: [],
          is_synthetic_fixture: true,
        }),
      );

      mountApp("/schema/explorer");
      await authenticateViaUi("analyst-a", server);

      await waitFor(() => {
        expect(screen.getByText(/kayıt bulunamadı|boş|şema bulunamadı/i)).toBeInTheDocument();
      });
    });

    it("T1-F10-04: logout purges in-memory bearer token, scoped views, and identity badge", async () => {
      mountApp("/history");
      await authenticateViaUi("analyst-a", server);
      expect(await screen.findByTestId("history-item-hist-tenant-a-01")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: /Çıkış|Oturumu Kapat/i }));

      await waitFor(() => {
        expect(screen.queryByTestId("history-item-hist-tenant-a-01")).not.toBeInTheDocument();
        expect(screen.queryByText(/analyst-a/i)).not.toBeInTheDocument();
      });
    });

    it("T1-F10-05: switching active connection updates scope and loads new connection resources", async () => {
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      const selectB = await screen.findByTestId("select-conn-conn-crm-b");
      fireEvent.click(selectB);

      await waitFor(() => {
        expect(server.requestsMatching("POST", /^\/v2\/connections\/conn-crm-b\/select$/)).toHaveLength(1);
      });

      await navigateViaLeftNav("/schema/explorer");
      expect(await screen.findByText(/SENTINEL_BETA_8002/i)).toBeInTheDocument();
      expect(screen.queryByText(/SENTINEL_ALPHA_9001/i)).not.toBeInTheDocument();
    });
  });

  // =========================================================================
  // Feature #11: Locale, Null-Safe & CSV Injection Utilities (5 tests)
  // =========================================================================
  describe("Feature #11: Locale, Null-Safe & CSV Injection Utilities", () => {
    it("T1-F11-01: formats deterministic server numbers in tr-TR locale without recalculation", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      expect(await screen.findByText("125.000,75")).toBeInTheDocument();
      expect(screen.getByText("84.000")).toBeInTheDocument();
    });

    it("T1-F11-02: renders measured 0 as '0' and null telemetry as 'Ölçüm yok'", async () => {
      server.setReadyState(
        { status: "ready", ready: true },
        {
          queue_depth: 0,
          active_model_profile: null,
          database_status: "ok",
          checked_at: FIXED_CLOCK_ISO,
        },
      );

      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("overview-queue")).toHaveTextContent("0");
      expect(screen.getByTestId("overview-model")).toHaveTextContent("Ölçüm yok");
    });

    it("T1-F11-03: SchemaExplorer uses Turkish-locale search (İstanbul <-> istanbul, I <-> ı) preserving identifier case", async () => {
      mountApp("/schema/explorer");
      await authenticateViaUi("analyst-a", server);

      const searchInput = await screen.findByTestId("schema-search-input");
      fireEvent.change(searchInput, { target: { value: "istanbul" } });

      expect(screen.getByTestId("explorer-row-erp_a.dealers.city")).toBeInTheDocument();
      expect(screen.queryByTestId("explorer-row-erp_a.dealers.dealer_id")).not.toBeInTheDocument();

      fireEvent.change(searchInput, { target: { value: "ığdır" } });
      expect(screen.getByTestId("explorer-row-erp_a.dealers.city")).toBeInTheDocument();
    });

    it("T1-F11-04: CSV export on ResultTable generates UTF-8 BOM and semicolon-delimited server values", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      fireEvent.click(await screen.findByTestId("workspace-approve-btn"));
      fireEvent.click(await screen.findByTestId("workspace-execute-btn"));

      const csvBtn = await screen.findByRole("button", { name: /CSV İndir/i });
      fireEvent.click(csvBtn);

      await waitFor(() => {
        expect(server.capturedExportBlobs.length).toBeGreaterThan(0);
      });
      const blob = server.capturedExportBlobs[0];
      expect(blob.text.startsWith("\uFEFF")).toBe(true);
      expect(blob.text).toContain("bayi_adi;net_ciro");
      expect(blob.text).toContain("Trabzon Merkez Bayi;125000.75");
    });

    it("T1-F11-05: formats UTC ISO timestamps cleanly in Turkish display without Invalid Date", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const checkedAt = await screen.findByTestId("overview-checked-at");
      expect(checkedAt.textContent).not.toContain("Invalid Date");
      expect(checkedAt.textContent).not.toContain("Ölçüm yok");
    });
  });

  // =========================================================================
  // Feature #12: F11.01 Overview (/overview) (5 tests)
  // =========================================================================
  describe("Feature #12: F11.01 Overview", () => {
    it("T1-F12-01 (V2-T-F11.01-01): fetches /health, /ready, /ready/details and displays telemetry & components", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("overview-readiness")).toHaveTextContent("Hazır");
      expect(screen.getByTestId("overview-queue")).toHaveTextContent("1");
      expect(screen.getByTestId("overview-model")).toHaveTextContent("qwen2.5-coder-7b-q4");
      expect(screen.getByTestId("overview-db")).toHaveTextContent("Hazır");
      expect(screen.getByTestId("component-database")).toBeInTheDocument();
    });

    it("T1-F12-02: manual refresh button re-queries readiness endpoints", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const initialCalls = server.requestsMatching("GET", /^\/ready\/details$/).length;
      const refreshBtn = screen.getByRole("button", { name: /Yenile|Sağlık.*Yenile/i });
      fireEvent.click(refreshBtn);

      await waitFor(() => {
        expect(server.requestsMatching("GET", /^\/ready\/details$/).length).toBeGreaterThan(
          initialCalls,
        );
      });
    });

    it("T1-F12-03 (UI-S05): distinguishes /health 200 ok from /ready 503 not_ready", async () => {
      server.setReadyState(
        { status: "not_ready", ready: false },
        { ready: false, status: "unavailable", database_status: "unavailable" },
      );

      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("overview-readiness")).toHaveTextContent("Hazır Değil");
      expect(screen.getByTestId("overview-db")).toHaveTextContent("Erişilemiyor");
    });

    it("T1-F12-04: clicking Overview Runtime or Connections link/card navigates while preserving context", async () => {
      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      const runtimeLink = await screen.findByRole("link", {
        name: /Çalışma Zamanı|Runtime|Model Profili/i,
      });
      fireEvent.click(runtimeLink);

      await waitFor(() => {
        expect(window.location.pathname).toBe("/runtime");
      });
    });

    it("T1-F12-05: shows synthetic fixture badge only when server DTO marks is_synthetic_fixture=true", async () => {
      server.setReadyState(
        { status: "ready", ready: true },
        { is_synthetic_fixture: false },
      );

      mountApp("/overview");
      await authenticateViaUi("admin-a", server);

      await screen.findByTestId("overview-readiness");
      expect(screen.queryByText("Sentetik Test Verisi")).not.toBeInTheDocument();
    });
  });

  // =========================================================================
  // Feature #13: F11.02 Query Workspace (/workspace) (5 tests)
  // =========================================================================
  describe("Feature #13: F11.02 Query Workspace", () => {
    it("T1-F13-01 (V2-T-F11.02-01, UI-S07): full exact-SQL HITL flow produces deterministic ResultReport without LLM regeneration", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      const input = screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i);
      fireEvent.change(input, {
        target: { value: "Geçen ay Trabzon'daki en çok satış yapan 5 bayi" },
      });
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      const approveBtn = await screen.findByTestId("workspace-approve-btn");
      await waitFor(() => expect(approveBtn).toBeEnabled());
      const llmCountAtPreview = server.llmGenerationCount;

      fireEvent.click(approveBtn);
      const execBtn = await screen.findByTestId("workspace-execute-btn");
      await waitFor(() => expect(execBtn).toBeEnabled());
      fireEvent.click(execBtn);

      expect(await screen.findByTestId("workspace-report")).toBeInTheDocument();
      expect(screen.getByRole("table")).toBeInTheDocument();
      expect(screen.getByRole("img")).toBeInTheDocument();
      expect(screen.getByText(/SQL Görüntüleme/i)).toBeInTheDocument();
      expect(server.llmGenerationCount).toBe(llmCountAtPreview);
      expect(server.l7ExecutionCount).toBe(1);
    });

    it("T1-F13-02 (UI-S10): clarification flow refines via /v2/sessions/{id}/turns and still requires explicit approval", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "İyi bayiler hangileri?" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      const clarInput = await screen.findByLabelText(/Eksik ölçüt/i);
      fireEvent.change(clarInput, { target: { value: "Geçen ay net ciroya göre ilk 5 bayi" } });
      fireEvent.click(screen.getByRole("button", { name: /Soruyu Tamamla ve Gönder/i }));

      const approveBtn = await screen.findByTestId("workspace-approve-btn");
      await waitFor(() => expect(approveBtn).toBeEnabled());
      expect(server.l7ExecutionCount).toBe(0);
    });

    it("T1-F13-03 (UI-S12): displays synthetic fixture badge clearly and keeps production HITL path separate from v1 bypass", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      await screen.findByTestId("workspace-provenance");
      expect(screen.getByText("Sentetik Test Verisi")).toBeInTheDocument();
      expect(server.requestsMatching("POST", /^\/v1\/query$/)).toHaveLength(0);
    });

    it("T1-F13-04: plan preview exposes tables, columns, metrics, and SQL preview before approval", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      expect(await screen.findByText(/erp_a\.dealers/i)).toBeInTheDocument();
      expect(screen.getByText(/net_sales/i)).toBeInTheDocument();
      expect(screen.getByText(/SELECT d\.dealer_name/i)).toBeInTheDocument();
    });

    it("T1-F13-05: cancelling preview plan clears pending state without calling /approve or /execute", async () => {
      mountApp("/workspace");
      await authenticateViaUi("analyst-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));

      await screen.findByTestId("workspace-approve-btn");
      const cancelBtn = screen.getByRole("button", { name: /İptal|Temizle/i });
      fireEvent.click(cancelBtn);

      expect(server.requestsMatching("POST", /\/approve$/)).toHaveLength(0);
      expect(server.requestsMatching("POST", /\/execute$/)).toHaveLength(0);
    });
  });

  // =========================================================================
  // Feature #14: F11.03–F11.05 Connections, Schema Graph & Explorer (6 tests)
  // =========================================================================
  describe("Feature #14: F11.03–F11.05 Connections, Schema Graph & Explorer", () => {
    it("T1-F14-01 (V2-T-F11.03-01): /connections lists authorized connections and switches active connection", async () => {
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("conn-item-conn-erp-a")).toBeInTheDocument();
      expect(screen.getByTestId("conn-item-conn-crm-b")).toBeInTheDocument();

      fireEvent.click(screen.getByTestId("select-conn-conn-crm-b"));
      await waitFor(() => {
        expect(screen.getByTestId("active-connection-id")).toHaveTextContent("conn-crm-b");
      });
    });

    it("T1-F14-02: admin creates connection with write-only secret_ref and clears secret input", async () => {
      mountApp("/connections");
      await authenticateViaUi("admin-a", server);

      const idInput = await screen.findByTestId("conn-id-input");
      const secretInput = screen.getByTestId("conn-secret-input");
      expect(secretInput).toHaveAttribute("type", "password");

      fireEvent.change(idInput, { target: { value: "conn-analytics-03" } });
      fireEvent.change(secretInput, { target: { value: "vault://trsql/analytics-03" } });
      fireEvent.click(screen.getByTestId("conn-create-submit"));

      expect(await screen.findByTestId("conn-item-conn-analytics-03")).toBeInTheDocument();
      expect((secretInput as HTMLInputElement).value).toBe("");
    });

    it("T1-F14-03 (V2-T-F11.04-01, UI-S15): /schema/graph renders qualified nodes, PKs, and composite FKs", async () => {
      mountApp("/schema/graph");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("graph-node-erp_a.dealers")).toHaveTextContent("[PK]");
      const edge = screen.getByTestId("graph-edge-fk_sales_dealer_composite");
      expect(edge).toHaveTextContent("dealer_id, region_id");
      expect(edge).toHaveTextContent("[N:1]");
    });

    it("T1-F14-04 (V2-T-F11.05-01): /schema/explorer renders columns/glossary and opens detail drawer", async () => {
      mountApp("/schema/explorer");
      await authenticateViaUi("analyst-a", server);

      const row = await screen.findByTestId("explorer-row-erp_a.sales.net_amount");
      fireEvent.click(within(row).getByRole("button"));

      const drawer = await screen.findByTestId("schema-explorer-detail");
      expect(drawer).toHaveTextContent("numeric(14,2)");
      expect(drawer).toHaveTextContent("Net Ciro");
    });

    it("T1-F14-05: navigating from SchemaGraph node opens SchemaExplorer without SQL in URL", async () => {
      mountApp("/schema/graph");
      await authenticateViaUi("analyst-a", server);

      const nodeCard = await screen.findByTestId("graph-node-erp_a.dealers");
      const inspectLink = within(nodeCard).getByRole("link", {
        name: /Gezginde Aç|İncele|Sütunlar/i,
      });
      fireEvent.click(inspectLink);

      await waitFor(() => {
        expect(window.location.pathname).toBe("/schema/explorer");
        expect(window.location.search).not.toMatch(/SELECT|FROM/i);
      });
    });

    it("T1-F14-06 (UI-S17): SchemaExplorer snapshot revision badge updates on connection reload", async () => {
      mountApp("/schema/explorer");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("schema-explorer-revision")).toHaveTextContent(
        "rev-a-02",
      );

      server.overrideRoute("GET", /^\/v2\/connections\/conn-erp-a\/schema$/, () =>
        jsonWireResponse({
          ...createSchemaFixture("conn-erp-a"),
          snapshot_revision: "rev-a-03",
        }),
      );

      fireEvent.click(screen.getByRole("button", { name: /Yenile/i }));
      await waitFor(() => {
        expect(screen.getByTestId("schema-explorer-revision")).toHaveTextContent("rev-a-03");
      });
    });
  });

  // =========================================================================
  // Feature #15: F11.06–F11.08 SQL Editor, Knowledge & Metrics (6 tests)
  // =========================================================================
  describe("Feature #15: F11.06–F11.08 SQL Editor, Knowledge & Metrics Catalog", () => {
    it("T1-F15-01 (V2-T-F11.06-01, UI-S19): /sql edits SQL when authorized and submits to POST /v2/sql/validate", async () => {
      mountApp("/sql");
      await authenticateViaUi("steward-a", server);

      const textarea = await screen.findByTestId("sql-editor-textarea");
      expect(textarea).not.toHaveAttribute("readonly");

      fireEvent.change(textarea, {
        target: { value: "SELECT dealer_name FROM erp_a.dealers LIMIT 3" },
      });
      expect(screen.getByTestId("sql-editor-reapproval-warning")).toBeInTheDocument();

      fireEvent.click(screen.getByTestId("sql-editor-submit-approval-btn"));
      await waitFor(() => {
        expect(server.requestsMatching("POST", /^\/v2\/sql\/validate$/)).toHaveLength(1);
      });
    });

    it("T1-F15-02: /sql triggers non-ANALYZE POST /v2/sql/explain and renders server plan", async () => {
      mountApp("/sql");
      await authenticateViaUi("analyst-a", server);

      fireEvent.click(await screen.findByTestId("sql-editor-explain-btn"));
      const output = await screen.findByTestId("sql-editor-explain-output");
      expect(output).toHaveTextContent("Seq Scan on erp_a.dealers");
    });

    it("T1-F15-03 (V2-T-F11.07-01): /knowledge filters by status and reviewer approves peer document", async () => {
      mountApp("/knowledge");
      await authenticateViaUi("steward-a", server);

      const filter = await screen.findByTestId("kb-status-filter");
      fireEvent.change(filter, { target: { value: "review" } });

      expect(screen.getByTestId("kb-doc-kb-net-sales-rule")).toBeInTheDocument();
      expect(screen.queryByTestId("kb-doc-kb-approved-fiscal")).not.toBeInTheDocument();

      fireEvent.click(screen.getByTestId("approve-doc-kb-net-sales-rule"));
      await waitFor(() => {
        expect(
          server.requestsMatching("POST", /^\/v2\/knowledge\/kb-net-sales-rule\/transition$/),
        ).toHaveLength(1);
      });
    });

    it("T1-F15-04 (V2-T-F11.08-01, UI-S22): /metrics-catalog renders formula diff, lineage, and activates approved metric", async () => {
      mountApp("/metrics-catalog");
      await authenticateViaUi("steward-a", server);

      expect(await screen.findByTestId("metric-diff-net_sales")).toHaveTextContent(
        "SUM(gross_amount) → SUM(gross_amount - return_amount)",
      );
      expect(screen.getByTestId("metric-card-net_sales")).toHaveTextContent(
        "erp_a.sales → erp_a.returns",
      );

      fireEvent.click(screen.getByTestId("activate-metric-net_sales"));
      await waitFor(() => {
        expect(
          server.requestsMatching("POST", /^\/v2\/metrics-catalog\/net_sales\/activate$/),
        ).toHaveLength(1);
      });
    });

    it("T1-F15-05 (UI-A10): SqlEditor resets draftSql when active plan changes from workspace", async () => {
      mountApp("/workspace");
      await authenticateViaUi("steward-a", server);

      fireEvent.change(
        screen.getByLabelText(/Veritabanına sormak istediğiniz Türkçe soru/i),
        { target: { value: "Trabzon bayileri net ciro" } },
      );
      fireEvent.click(screen.getByRole("button", { name: /Plan|Önizle|Sorguyu Çalıştır/i }));
      await screen.findByTestId("workspace-approve-btn");

      await navigateViaLeftNav("/sql");
      const textarea = (await screen.findByTestId("sql-editor-textarea")) as HTMLTextAreaElement;
      expect(textarea.value).toContain("erp_a.dealers");
    });

    it("T1-F15-06: Knowledge and Metrics pages display content hashes and version numbers verbatim", async () => {
      mountApp("/knowledge");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("kb-doc-kb-net-sales-rule")).toHaveTextContent("v2");
      expect(screen.getByTestId("kb-doc-kb-net-sales-rule")).toHaveTextContent("hash_kb_ne");
    });
  });

  // =========================================================================
  // Feature #16: F11.09–F11.12 Runtime, Security, Benchmark & Compare (8 tests)
  // =========================================================================
  describe("Feature #16: F11.09–F11.12 Runtime, Security, Benchmark & Compare", () => {
    it("T1-F16-01 (V2-T-F11.09-01, UI-S23): /runtime displays VRAM budget/lease and performs authorized swap", async () => {
      mountApp("/runtime");
      await authenticateViaUi("operator-a", server);

      expect(await screen.findByTestId("runtime-vram-budget")).toHaveTextContent("8192 MiB");
      expect(screen.getByTestId("runtime-lease")).toHaveTextContent("Serbest");

      fireEvent.click(screen.getByTestId("swap-btn-qwen2.5-coder-3b-q4"));
      await waitFor(() => {
        expect(screen.getByTestId("runtime-active-profile")).toHaveTextContent(
          "qwen2.5-coder-3b-q4",
        );
      });
    });

    it("T1-F16-02 (V2-T-F11.10-01, UI-S24): /security renders role scopes, paired scenarios, and admin updates max_rows", async () => {
      mountApp("/security");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("role-card-analyst")).toHaveTextContent("Max Satır: 100");
      expect(screen.getByTestId("paired-case-sc-rbac-01")).toBeInTheDocument();

      fireEvent.change(screen.getByTestId("max-rows-input"), { target: { value: "250" } });
      fireEvent.click(screen.getByTestId("policy-save-btn"));

      await waitFor(() => {
        expect(screen.getByTestId("role-card-analyst")).toHaveTextContent("Max Satır: 250");
      });
    });

    it("T1-F16-03 (V2-T-F11.11-01, UI-S26): /benchmark validates manifest and launches dev synthetic_dry_run", async () => {
      mountApp("/benchmark");
      await authenticateViaUi("operator-a", server);

      fireEvent.change(await screen.findByTestId("benchmark-dataset-select"), {
        target: { value: "trsql-dev-v1" },
      });
      fireEvent.change(screen.getByTestId("benchmark-mode-select"), {
        target: { value: "synthetic_dry_run" },
      });
      fireEvent.click(screen.getByTestId("benchmark-launch-btn"));

      await waitFor(() => {
        expect(server.requestsMatching("POST", /^\/v2\/benchmarks$/)).toHaveLength(1);
        expect(screen.getByTestId("run-row-run-synth-02")).toBeInTheDocument();
      });
    });

    it("T1-F16-04: /benchmark cancels an active synthetic benchmark job via POST /v2/benchmarks/{id}/cancel", async () => {
      mountApp("/benchmark");
      await authenticateViaUi("operator-a", server);

      fireEvent.click(await screen.findByTestId("benchmark-launch-btn"));
      const runRow = await screen.findByTestId("run-row-run-synth-02");
      const cancelBtn = within(runRow).getByRole("button", { name: /İptal|Durdur/i });
      fireEvent.click(cancelBtn);

      await waitFor(() => {
        expect(
          server.requestsMatching("POST", /^\/v2\/benchmarks\/run-synth-02\/cancel$/),
        ).toHaveLength(1);
      });
    });

    it("T1-F16-05 (V2-T-F11.12-01, UI-S29): /experiments/compare computes +10.0 puan EX delta for hash-matched runs", async () => {
      mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);

      const delta = await screen.findByTestId("compare-delta-summary");
      expect(delta).toHaveTextContent("10.0 puan");
      expect(screen.getByTestId("compare-card-run-base-01")).toHaveTextContent("abc12345");
      expect(screen.getByTestId("compare-card-run-cand-02")).toHaveTextContent("def67890");
    });

    it("T1-F16-06: /runtime displays active profile process/device VRAM and queue depth accurately", async () => {
      mountApp("/runtime");
      await authenticateViaUi("operator-a", server);

      expect(await screen.findByTestId("runtime-process-vram")).toHaveTextContent("5120 MiB");
      expect(screen.getByTestId("runtime-device-vram")).toHaveTextContent("6144 MiB");
      expect(screen.getByTestId("runtime-queue-depth")).toHaveTextContent("1");
    });

    it("T1-F16-07: /security displays server-authoritative notice banner prominently", async () => {
      mountApp("/security");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("server-authoritative-banner")).toHaveTextContent(
        /Sunucu yetkili politika kaynağı/i,
      );
    });

    it("T1-F16-08: /experiments/compare shows CI bounds and p95 latency per run card", async () => {
      mountApp("/experiments/compare");
      await authenticateViaUi("analyst-a", server);

      const baseCard = await screen.findByTestId("compare-card-run-base-01");
      expect(baseCard).toHaveTextContent("[19.0%, 42.0%]");
      expect(baseCard).toHaveTextContent("420 ms");
    });
  });

  // =========================================================================
  // Feature #17: F11.13–F11.16 Audit, Dashboard, History & Settings (8 tests)
  // =========================================================================
  describe("Feature #17: F11.13–F11.16 Audit, Dashboard, History & Settings", () => {
    it("T1-F17-01 (V2-T-F11.13-01, UI-S30, UI-S31): /audit renders tenant timeline, stage filter, and admin global metrics", async () => {
      mountApp("/audit");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("audit-global-metrics")).toHaveTextContent("Toplam İstek: 42");
      expect(screen.getByTestId("audit-event-ev-a-01")).toBeInTheDocument();

      fireEvent.change(screen.getByTestId("audit-stage-filter"), {
        target: { value: "L6_VALIDATION" },
      });
      expect(screen.getByTestId("audit-event-ev-a-01")).toBeInTheDocument();
      expect(screen.queryByTestId("audit-event-ev-a-02")).not.toBeInTheDocument();
    });

    it("T1-F17-02 (V2-T-F11.14-01, UI-S32): /dashboard renders deterministic KPIs, grand total, and provenance hashes", async () => {
      mountApp("/dashboard");
      await authenticateViaUi("analyst-a", server);

      expect(await screen.findByTestId("dashboard-provenance")).toHaveTextContent("plan_hash_da");
      expect(screen.getByTestId("dash-kpi-net_sales")).toHaveTextContent("1.250.000,75 TL");
      expect(screen.getByTestId("widget-total-w-city-sales")).toHaveTextContent(
        "Tam Toplam: 1.250.000,75 TL",
      );
    });

    it("T1-F17-03 (UI-S33, UI-S34): /dashboard triggers server CSV/PDF export and drilldown via validated plan", async () => {
      mountApp("/dashboard");
      await authenticateViaUi("analyst-a", server);

      fireEvent.click(await screen.findByTestId("dashboard-export-csv-btn"));
      fireEvent.click(screen.getByTestId("dashboard-export-pdf-btn"));

      await waitFor(() => {
        expect(server.requestsMatching("POST", /^\/v2\/exports$/)).toHaveLength(2);
      });

      fireEvent.click(screen.getByTestId("widget-drill-w-city-sales"));
      await waitFor(() => {
        expect(window.location.pathname).toBe("/workspace");
        expect(server.requestsMatching("POST", /^\/v2\/dashboard\/drilldown$/)).toHaveLength(1);
      });
    });

    it("T1-F17-04 (V2-T-F11.15-01, UI-S36): /history reloads non-expired item into /workspace without auto-executing", async () => {
      mountApp("/history");
      await authenticateViaUi("analyst-a", server);

      fireEvent.click(await screen.findByTestId("history-reload-hist-tenant-a-01"));

      await waitFor(() => {
        expect(window.location.pathname).toBe("/workspace");
      });
      const questionBox = screen.getByLabelText(
        /Veritabanına sormak istediğiniz Türkçe soru/i,
      ) as HTMLTextAreaElement;
      expect(questionBox.value).toContain("Trabzon");
      expect(server.l7ExecutionCount).toBe(0);
    });

    it("T1-F17-05 (UI-S36): /history clear calls DELETE /v2/history and empties list cleanly", async () => {
      mountApp("/history");
      await authenticateViaUi("analyst-a", server);

      fireEvent.click(await screen.findByTestId("history-clear-btn"));
      await waitFor(() => {
        expect(server.requestsMatching("DELETE", /^\/v2\/history$/)).toHaveLength(1);
        expect(screen.queryByTestId("history-item-hist-tenant-a-01")).not.toBeInTheDocument();
      });
    });

    it("T1-F17-06 (V2-T-F11.16-01): /settings renders 30/30 scenarios and allows authorized release approval", async () => {
      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      expect(await screen.findByTestId("settings-checks")).toHaveTextContent("30/30");
      expect(screen.getByTestId("settings-checks")).toHaveTextContent("Dış Ağ Çağrıları: 0");

      const approveBtn = screen.getByTestId("settings-release-btn");
      expect(approveBtn).toBeEnabled();
      fireEvent.click(approveBtn);

      await waitFor(() => {
        expect(server.requestsMatching("POST", /^\/v2\/settings\/release\/approve$/)).toHaveLength(
          1,
        );
      });
    });

    it("T1-F17-07: /settings triggers authorized rollback to rollbackTag", async () => {
      mountApp("/settings");
      await authenticateViaUi("admin-a", server);

      const rollbackBtn = await screen.findByTestId("settings-rollback-btn");
      expect(rollbackBtn).toBeEnabled();
      fireEvent.click(rollbackBtn);

      await waitFor(() => {
        expect(
          server.requestsMatching("POST", /^\/v2\/settings\/release\/rollback$/),
        ).toHaveLength(1);
      });
    });

    it("T1-F17-08: /audit paginates/filters cleanly and suppresses raw prompt text when contains_raw_prompt=true", async () => {
      mountApp("/audit");
      await authenticateViaUi("admin-a", server);

      const maskedEv = await screen.findByTestId("audit-event-ev-a-02");
      expect(maskedEv).toHaveTextContent(/maskelendi/i);
      expect(maskedEv.textContent).not.toContain("RAW_PROMPT_LEAK_SHOULD_NOT_SHOW");
    });
  });
});
