import type { ConnectionOption, ConnectionView } from "../types/contracts";

/** The authenticated workspace may only resolve a registered, enabled PostgreSQL connection. */
export function resolvePostgresConnections(view: ConnectionView, currentId: string): {
  options: readonly ConnectionOption[];
  selectedId: string | null;
} {
  const options = view.connections
    .filter((item) => item.enabled && item.ready !== false && /^(postgres|postgresql)$/i.test(item.dialect))
    .map((item) => ({ id: item.connectionId, label: item.connectionId + " (PostgreSQL)", description: item.allowedSchemas.join(", ") }));
  const has = (id: string | null) => id !== null && options.some((option) => option.id === id);
  const selectedId = has(currentId) ? currentId : has(view.activeConnectionId) ? view.activeConnectionId : options.length === 1 ? options[0].id : null;
  return { options, selectedId };
}
