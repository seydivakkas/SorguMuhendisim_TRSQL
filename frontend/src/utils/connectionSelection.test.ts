import { describe, expect, it } from "vitest";
import { resolvePostgresConnections } from "./connectionSelection";
import type { ConnectionListItem, ConnectionView } from "../types/contracts";

const item = (connectionId: string, dialect = "postgres", enabled = true, ready: boolean | null = true): ConnectionListItem => ({connectionId,dialect,enabled,ready,allowedSchemas:["public"],revision:1});
const view = (connections: ConnectionListItem[], activeConnectionId: string | null = null): ConnectionView => ({connections,activeConnectionId,canManageConnections:false});
describe("resolvePostgresConnections", () => {
  it("resolves default instead of inventing conn-erp-a", () => expect(resolvePostgresConnections(view([item("default")]),"demo").selectedId).toBe("default"));
  it("preserves an authorized current selection", () => expect(resolvePostgresConnections(view([item("a"),item("b")],"a"),"b").selectedId).toBe("b"));
  it("does not invent a selection among several", () => expect(resolvePostgresConnections(view([item("a"),item("b")]),"demo").selectedId).toBeNull());
  it("filters SQLite, disabled and unavailable connections", () => expect(resolvePostgresConnections(view([item("sqlite","sqlite"),item("disabled","postgres",false),item("not-ready","postgres",true,false)]),"demo").options).toEqual([]));
});
