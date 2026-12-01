# V2/F6.12 — Yeni SQL Lehçesi ve Adaptör Değerlendirme Çalışması

Bu doküman MySQL, DuckDB ve SQL Server (`mssql`) motorlarının TRSQL 2.0 güvenlik,
yetkilendirme, zaman aşımı, SQLGlot AST uyumu ve lisans ölçütlerine göre değerlendirme
protokolünü özetler. Kod karşılığı: [capability_matrix.py](../../backend/database_adapters/capability_matrix.py).

## Değerlendirme Matrisi

| Lehçe | Sürücü | Salt-Okunur Rol | RBAC / RLS | Zaman Aşımı (`timeout`) | SQLGlot AST | Lisans | Karar |
|---|---|---|---|---|---|---|---|
| `postgres` | `psycopg` | Evet | Evet (RLS + oturum rolü) | Evet (`statement_timeout`) | Evet | LGPL-3.0 | **APPROVED** |
| `sqlite` | `sqlite3` (stdlib) | Evet (`query_only` + authorizer) | Hayır (uygulama + authorizer) | Evet (progress handler) | Evet | PSF / PD | **APPROVED (yalnız test/yerel)** |
| `mysql` | `pymysql` | Evet | Hayır (yerel RLS yok) | Evet (`MAX_EXECUTION_TIME`) | Evet | MIT / GPLv2 | **DEFERRED (runtime dışı)** |
| `duckdb` | `duckdb` | Kısıtlı (`access_mode`) | Hayır | Hayır (standart yok) | Evet | MIT | **DEFERRED (runtime dışı)** |
| `mssql` | `pyodbc` | Evet | Evet | Evet | Evet | MIT + OS ODBC | **DEFERRED (runtime dışı)** |

## Değişmez Kural

`RuntimeAdapterRegistry`, `DialectCapabilityMatrix.assert_approved_for_runtime()` kontrolünden
geçmeyen (`approved_for_runtime=False` veya `DEFERRED`/`REJECTED`) hiçbir adaptörü çalışma
zamanına kaydetmez ve çözümlemez. Yeni bir veritabanı sürücüsü eklemek için ayrı ADR,
`backend/boundaries.toml` güncellemesi ve security gate doğrulaması zorunludur.
