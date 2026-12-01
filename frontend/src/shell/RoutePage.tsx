import type { ReactNode } from "react";
import { App } from "../App";
import { Audit } from "../pages/Audit";
import { Benchmark } from "../pages/Benchmark";
import { Compare } from "../pages/Compare";
import { Connections } from "../pages/Connections";
import { Dashboard } from "../pages/Dashboard";
import { History } from "../pages/History";
import { Knowledge } from "../pages/Knowledge";
import { Metrics } from "../pages/Metrics";
import { Overview } from "../pages/Overview";
import { Runtime } from "../pages/Runtime";
import { SchemaExplorer } from "../pages/SchemaExplorer";
import { SchemaGraph } from "../pages/SchemaGraph";
import { Security } from "../pages/Security";
import { Settings } from "../pages/Settings";
import { SqlEditor } from "../pages/SqlEditor";
import type { StudioRoute } from "./routes";

/**
 * Render a route's existing page component.
 *
 * Pages that are not wired to a backend receive `null` data and no callbacks,
 * so they show their own empty state and every action stays disabled. No
 * fixture or placeholder data is passed (no fake success).
 */
export function RoutePage({ route }: { readonly route: StudioRoute }): ReactNode {
  switch (route.key) {
    case "workspace":
      return <App />;
    case "overview":
      return <Overview health={null} />;
    case "sql":
      return <SqlEditor state={null} />;
    case "history":
      return <History view={null} />;
    case "connections":
      return <Connections view={null} />;
    case "schema-graph":
      return <SchemaGraph graph={null} />;
    case "schema-explorer":
      return <SchemaExplorer view={null} />;
    case "knowledge":
      return <Knowledge view={null} />;
    case "metrics-catalog":
      return <Metrics view={null} />;
    case "dashboard":
      return <Dashboard view={null} />;
    case "audit":
      return <Audit view={null} />;
    case "runtime":
      return <Runtime runtime={null} />;
    case "benchmark":
      return <Benchmark view={null} />;
    case "compare":
      return <Compare view={null} />;
    case "security":
      return <Security view={null} />;
    case "settings":
      return <Settings view={null} />;
    default:
      return null;
  }
}
