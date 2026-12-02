import type { CellValue, ResultReport } from "../types/contracts";

export const UNKNOWN_METRIC_LABEL = "Ölçüm yok";

const INT_FORMATTER = new Intl.NumberFormat("tr-TR", {
  maximumFractionDigits: 0,
});

const FLOAT_FORMATTER = new Intl.NumberFormat("tr-TR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
});

export interface MetricFormatOptions {
  readonly suffix?: string;
  readonly decimals?: number;
  readonly multiplier?: number;
}

/**
 * Format a numeric metric in ``tr-TR`` locale while preserving the distinction
 * between a measured ``0`` ("0") and a missing/unmeasured metric ("Ölçüm yok").
 */
export function formatNullableMetric(
  value: number | null | undefined,
  options?: MetricFormatOptions,
): string {
  if (
    value === null ||
    value === undefined ||
    typeof value !== "number" ||
    !Number.isFinite(value)
  ) {
    return UNKNOWN_METRIC_LABEL;
  }

  const rawScaled =
    options?.multiplier !== undefined ? value * options.multiplier : value;
  if (!Number.isFinite(rawScaled)) {
    return UNKNOWN_METRIC_LABEL;
  }
  const scaled = Object.is(rawScaled, -0) ? 0 : rawScaled;

  let formatted: string;
  if (options?.decimals !== undefined) {
    const decimals = Math.max(0, Math.min(8, Math.trunc(options.decimals)));
    formatted = new Intl.NumberFormat("tr-TR", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(scaled);
  } else if (Number.isInteger(scaled)) {
    formatted = INT_FORMATTER.format(scaled);
  } else {
    formatted = FLOAT_FORMATTER.format(scaled);
  }

  if (!options?.suffix) {
    return formatted;
  }
  return options.suffix === "%"
    ? `${formatted}%`
    : `${formatted} ${options.suffix}`;
}

export const formatMetricOrUnknown = formatNullableMetric;

export function formatNullableText(
  value: string | null | undefined,
  fallback = UNKNOWN_METRIC_LABEL,
): string {
  if (typeof value !== "string") {
    return fallback;
  }
  const trimmed = value.trim();
  return trimmed ? trimmed : fallback;
}

export function formatUtcToTrDateTime(
  iso: string | null | undefined,
  fallback = UNKNOWN_METRIC_LABEL,
): string {
  if (!iso || typeof iso !== "string") {
    return fallback;
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return fallback;
  }
  return parsed.toLocaleString("tr-TR");
}

/**
 * Deterministic Turkish-locale case folding (``I`` -> ``ı``, ``İ`` -> ``i``)
 * stripping combining dot accents left by decomposed Unicode forms.
 */
export function trCasefold(text: string): string {
  return text
    .normalize("NFC")
    .replace(/İ/g, "i")
    .replace(/I/g, "ı")
    .toLocaleLowerCase("tr-TR")
    .replace(/\u0307/g, "");
}

/**
 * Turkish locale-aware case-insensitive substring check.
 */
export function trIncludes(haystack: string, needle: string): boolean {
  const cleanNeedle = needle.trim();
  if (!cleanNeedle) {
    return true;
  }
  return trCasefold(haystack).includes(trCasefold(cleanNeedle));
}

/**
 * Format a server-provided cell value for display in Turkish locale without
 * altering, rounding away precision, or recalculating any numbers (ADR-0008).
 */
export function formatTrCellValue(value: CellValue): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "boolean") {
    return value ? "Evet" : "Hayır";
  }
  if (typeof value === "number") {
    if (!Number.isFinite(value)) {
      return String(value);
    }
    const safeValue = Object.is(value, -0) ? 0 : value;
    if (Number.isInteger(safeValue)) {
      return INT_FORMATTER.format(safeValue);
    }
    return FLOAT_FORMATTER.format(safeValue);
  }
  return String(value);
}

/**
 * Purely informational helper extracting table identifiers mentioned in ``report.sql``
 * for HITL display preview. Never used for security or authorization decisions.
 */
export function extractTablesFromSqlPreview(sql: string): string[] {
  const found = new Set<string>();
  const regex = /\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_."`]*)/gi;
  let match: RegExpExecArray | null = regex.exec(sql);
  while (match !== null) {
    const raw = match[1].replace(/["`]/g, "").trim();
    if (raw && !raw.startsWith("(")) {
      found.add(raw);
    }
    match = regex.exec(sql);
  }
  return Array.from(found);
}

const DOMAIN_TABLE_HINTS: ReadonlyArray<readonly [RegExp, string]> = [
  [/bayi/i, "dealers / bayiler"],
  [/sat[ıi][sş]|ciro|has[ıi]lat/i, "sales / siparisler"],
  [/m[üu][sş]teri/i, "musteriler"],
  [/[üu]r[üu]n|kategori/i, "urunler / kategoriler"],
  [/iade/i, "iadeler"],
  [/fatura|[öo]deme/i, "faturalar / odemeler"],
  [/stok|depo/i, "stok_hareketleri / depolar"],
  [/[çc]al[ıi][sş]an|maa[sş]|departman/i, "calisanlar / departmanlar (sunucu RBAC denetimli)"],
];

/**
 * Informational pre-flight table hint for the HITL confirmation dialog before
 * submitting to the backend. Actual schema linking & RBAC run strictly server-side.
 */
export function inferInformationalTableHints(question: string): string[] {
  const hints: string[] = [];
  for (const [pattern, label] of DOMAIN_TABLE_HINTS) {
    if (pattern.test(question)) {
      hints.push(label);
    }
  }
  return hints;
}

const CSV_FORMULA_TRIGGER = /^\s*[=+\-@\t\r]/;

/**
 * Neutralize spreadsheet formula triggers (leading whitespace/control + ``=``,
 * ``+``, ``-``, ``@``, ``\t``, ``\r``) on untrusted string cells/headers.
 */
export function neutralizeCsvText(raw: string): string {
  if (raw.length === 0) {
    return raw;
  }
  if (CSV_FORMULA_TRIGGER.test(raw)) {
    return `'${raw}`;
  }
  return raw;
}

function csvEscape(raw: string): string {
  if (/[;"\n\r]/.test(raw)) {
    return `"${raw.replace(/"/g, '""')}"`;
  }
  return raw;
}

/**
 * Export exact server-returned rows as CSV with zero client-side recalculation
 * and formula-injection neutralization on string cells and headers.
 */
export function buildReportCsv(report: ResultReport): string {
  const header = report.columns
    .map((c) => csvEscape(neutralizeCsvText(String(c))))
    .join(";");
  const lines = report.rows.map((row) =>
    row
      .map((cell) => {
        if (cell === null || cell === undefined) {
          return "";
        }
        if (typeof cell === "number") {
          return Number.isFinite(cell)
            ? csvEscape(String(cell))
            : csvEscape(UNKNOWN_METRIC_LABEL);
        }
        if (typeof cell === "boolean") {
          return csvEscape(String(cell));
        }
        return csvEscape(neutralizeCsvText(String(cell)));
      })
      .join(";"),
  );
  return "\uFEFF" + [header, ...lines].join("\r\n");
}
