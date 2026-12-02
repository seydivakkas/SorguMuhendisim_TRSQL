import type { SchemaGraphView } from "../types/contracts";

interface SchemaGraphProps {
  readonly graph: SchemaGraphView | null;
  readonly onInspectTable?: (qualifiedName: string) => void;
}

export function SchemaGraph({ graph, onInspectTable }: SchemaGraphProps) {
  if (!graph) {
    return (
      <section className="schema-graph-panel" aria-label="ER Şema Diyagramı" role="region">
        <h2>Varlık-İlişki (ER) Diyagramı</h2>
        <p data-testid="schema-graph-empty">Kapsamlı şema verisi yok</p>
      </section>
    );
  }

  const deniedSet = new Set((graph.deniedTables ?? []).map((t) => t.toLowerCase()));
  const visibleNodes = graph.nodes.filter(
    (node) =>
      !deniedSet.has(node.qualifiedName.toLowerCase()) &&
      !deniedSet.has(node.tableName.toLowerCase()),
  );
  const visibleNames = new Set(visibleNodes.map((n) => n.qualifiedName.toLowerCase()));

  const visibleEdges = graph.edges.filter(
    (edge) =>
      visibleNames.has(edge.fromTable.toLowerCase()) &&
      visibleNames.has(edge.toTable.toLowerCase()),
  );

  return (
    <section className="schema-graph-panel" aria-label="ER Şema Diyagramı" role="region">
      <div className="schema-graph-header">
        <h2>Varlık-İlişki (ER) Diyagramı</h2>
        {graph.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
        <small data-testid="schema-graph-scope">
          Bağlantı: {graph.connectionId} · Kapsam: {graph.scopeHash.slice(0, 12)}
        </small>
      </div>

      {visibleNodes.length === 0 ? (
        <p data-testid="schema-graph-empty">
          Kapsamlı şema verisi yok (düğüm bulunamadı).
        </p>
      ) : (
        <div className="schema-graph-nodes" data-testid="schema-graph-nodes">
          {visibleNodes.map((node) => (
            <article
              key={node.qualifiedName}
              className="schema-node-card"
              data-testid={`graph-node-${node.qualifiedName}`}
            >
              <div className="card-header">
                <h3>{node.qualifiedName}</h3>
                <a
                  href="/schema/explorer"
                  onClick={(e) => {
                    if (onInspectTable) {
                      e.preventDefault();
                      onInspectTable(node.qualifiedName);
                    }
                  }}
                >
                  Gezginde Aç
                </a>
              </div>
              <ul>
                {node.columns.map((col) => (
                  <li key={col.name}>
                    {col.name}: {col.dataType}
                    {col.isPrimaryKey ? " [PK]" : ""}
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}

      <ul className="schema-graph-edges" data-testid="schema-graph-edges">
        {visibleEdges.map((edge) => (
          <li
            key={edge.constraintName}
            data-testid={`graph-edge-${edge.constraintName}`}
          >
            <span>
              {edge.fromTable} ({edge.fromColumns.join(", ")}) → {edge.toTable} (
              {edge.toColumns.join(", ")})
            </span>{" "}
            <strong data-testid={`edge-cardinality-${edge.constraintName}`}>
              [{edge.cardinality}]
            </strong>
          </li>
        ))}
      </ul>
    </section>
  );
}
