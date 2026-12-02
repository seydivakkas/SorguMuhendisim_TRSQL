import { useEffect, useState } from "react";
import type { SchemaExplorerEntry, SchemaView } from "../types/contracts";

interface SchemaExplorerProps {
  readonly view: SchemaView | null;
  readonly onRefresh?: () => void;
  readonly loading?: boolean;
}

export function SchemaExplorer({ view, onRefresh, loading }: SchemaExplorerProps) {
  const [search, setSearch] = useState("");
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  const scopeSignature = view ? `${view.connectionId}:${view.scopeHash}:${view.schemaHash}` : "";

  useEffect(() => {
    setSearch("");
    setSelectedKey(null);
  }, [scopeSignature]);

  if (!view) {
    return (
      <section className="schema-explorer-panel" aria-label="Şema Gezgini" role="region">
        <h2>Şema Gezgini</h2>
        <p data-testid="schema-explorer-empty">Kapsamlı şema bulunamadı</p>
      </section>
    );
  }

  const query = search.trim().toLocaleLowerCase("tr-TR");
  const filteredEntries = view.entries.filter((entry) => {
    if (!query) {
      return true;
    }
    return (
      entry.qualifiedTable.toLocaleLowerCase("tr-TR").includes(query) ||
      entry.columnName.toLocaleLowerCase("tr-TR").includes(query) ||
      entry.description.toLocaleLowerCase("tr-TR").includes(query) ||
      entry.canonicalTerms.some((term) =>
        term.toLocaleLowerCase("tr-TR").includes(query),
      )
    );
  });

  const entryKey = (e: SchemaExplorerEntry) => `${e.qualifiedTable}.${e.columnName}`;
  const selectedEntry = filteredEntries.find((e) => entryKey(e) === selectedKey) ?? null;

  return (
    <section className="schema-explorer-panel" aria-label="Şema Gezgini" role="region">
      <div className="schema-explorer-header">
        <h2>Şema Gezgini</h2>
        <div className="input-row">
          {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
          <small data-testid="schema-explorer-revision">
            Sürüm: {view.snapshotRevision} · Kapsam: {view.scopeHash.slice(0, 12)}
          </small>
          {onRefresh && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={onRefresh}
              disabled={loading}
              data-testid="schema-explorer-refresh-btn"
            >
              Yenile
            </button>
          )}
        </div>
      </div>

      <input
        type="search"
        aria-label="Tablo veya sütun ara"
        placeholder="Tablo, sütun veya terim ara..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        data-testid="schema-search-input"
      />

      {filteredEntries.length === 0 ? (
        <p data-testid="schema-explorer-empty">
          {view.entries.length === 0
            ? "Kapsamlı şema kaydı bulunamadı (boş)."
            : "Aramayla eşleşen kayıt bulunamadı."}
        </p>
      ) : (
        <ul className="schema-explorer-list" data-testid="schema-explorer-list">
          {filteredEntries.map((entry) => {
            const key = entryKey(entry);
            return (
              <li key={key} data-testid={`explorer-row-${key}`}>
                <button type="button" onClick={() => setSelectedKey(key)}>
                  <strong>{key}</strong> · {entry.dataType}
                  {entry.isPrimaryKey ? " [PK]" : ""}
                </button>
                <span data-testid={`explorer-desc-${key}`}>{entry.description}</span>
              </li>
            );
          })}
        </ul>
      )}

      {selectedEntry && (
        <aside className="schema-explorer-detail" data-testid="schema-explorer-detail">
          <h3>
            {selectedEntry.qualifiedTable}.{selectedEntry.columnName}
          </h3>
          <p>Tip: {selectedEntry.dataType}</p>
          <p>Açıklama: {selectedEntry.description}</p>
          <p>Terimler: {selectedEntry.canonicalTerms.join(", ") || "Tanımsız"}</p>
        </aside>
      )}
    </section>
  );
}
