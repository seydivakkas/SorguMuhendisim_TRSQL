import type { ComparisonRunCard, ComparisonView } from "../types/contracts";

interface CompareProps {
  readonly view: ComparisonView | null;
}

function formatPct(val: number | null): string {
  if (val === null) {
    return "Ölçüm yok";
  }
  return `${(val * 100).toFixed(1)}%`;
}

function formatRunCard(run: ComparisonRunCard) {
  return (
    <article className="compare-card" data-testid={`compare-card-${run.runId}`}>
      <h3>
        {run.label} ({run.splitScope})
      </h3>
      <p>Veri Seti: {run.datasetName} (n={run.sampleSize})</p>
      <p>EX: {formatPct(run.exRate)} (payda={run.exDenominator})</p>
      <p>
        CI:{" "}
        {run.ciLow !== null && run.ciHigh !== null
          ? `[${formatPct(run.ciLow)}, ${formatPct(run.ciHigh)}]`
          : "Ölçüm yok"}
      </p>
      <p>p95 Gecikme: {run.p95LatencyMs !== null ? `${run.p95LatencyMs} ms` : "Ölçüm yok"}</p>
      <p>Kaynak Commit: {run.gitSha.slice(0, 8)}</p>
    </article>
  );
}

export function Compare({ view }: CompareProps) {
  if (!view) {
    return (
      <section className="compare-panel" aria-label="Deney Karşılaştırması" role="region">
        <h2>Deney Karşılaştırması</h2>
        <p data-testid="compare-empty">Karşılaştırılacak deney bulunamadı</p>
      </section>
    );
  }

  const { baseline, candidate } = view;
  const sameDataset = baseline.datasetName === candidate.datasetName;
  const sameSample = baseline.sampleSize === candidate.sampleSize;
  const sameScope = baseline.splitScope === candidate.splitScope;
  const sameSplitHash =
    !baseline.splitHash ||
    !candidate.splitHash ||
    baseline.splitHash === candidate.splitHash;
  const sameSampleHash =
    !baseline.sampleIdHash ||
    !candidate.sampleIdHash ||
    baseline.sampleIdHash === candidate.sampleIdHash;
  const sameMetricVersion =
    !baseline.metricVersion ||
    !candidate.metricVersion ||
    baseline.metricVersion === candidate.metricVersion;
  const sameEvaluatorVersion =
    !baseline.evaluatorVersion ||
    !candidate.evaluatorVersion ||
    baseline.evaluatorVersion === candidate.evaluatorVersion;
  const cleanWorkingTree = !baseline.isDirty && !candidate.isDirty;
  const pairedAllowed = baseline.paired !== false && candidate.paired !== false;
  const comparable =
    sameDataset &&
    sameSample &&
    sameScope &&
    sameSplitHash &&
    sameSampleHash &&
    sameMetricVersion &&
    sameEvaluatorVersion &&
    cleanWorkingTree &&
    pairedAllowed;

  const exDelta =
    comparable && baseline.exRate !== null && candidate.exRate !== null
      ? candidate.exRate - baseline.exRate
      : null;

  return (
    <section className="compare-panel" aria-label="Deney Karşılaştırması" role="region">
      <div className="compare-header">
        <h2>Deney Karşılaştırması</h2>
        {view.isSyntheticFixture && <span className="badge warn">Sentetik Test Verisi</span>}
      </div>

      <div className="compare-cards">
        {formatRunCard(baseline)}
        {formatRunCard(candidate)}
      </div>

      {!comparable ? (
        <p role="alert" data-testid="compare-mismatch-error">
          Geçersiz karşılaştırma: Tam (full) ile pilot koşusu, farklı veri setleri veya farklı
          örneklem boyutları yan yana fark (delta) olarak birleştirilemez.
        </p>
      ) : (
        <div className="compare-delta" data-testid="compare-delta-summary">
          <strong>Eşli EX Farkı:</strong>{" "}
          {exDelta !== null ? `${(exDelta * 100).toFixed(1)} puan` : "Ölçüm yok"} (n=
          {baseline.sampleSize}, {baseline.splitScope})
        </div>
      )}
    </section>
  );
}
