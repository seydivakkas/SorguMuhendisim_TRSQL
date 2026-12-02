# Yol Haritası ve Araştırma Paketleri (AR-01–AR-10 & TRSQL 2.0)

TRSQL mimarisi **v1.0.0** düzeyinde AR-01–AR-09 araştırma/ablasyon kararları (`ADR-0012–0017`)
ve AR-10 ürünleştirme görevleriyle tamamlanmış; ardından **TRSQL 2.0 (F0–F11 & Studio V2)**
ile fail-closed üretim kurulumu, yetenek tabanlı RBAC, kalıcı iki aşamalı HITL plan/onay/yürütme
ve 16 rotalı React + TypeScript Studio arayüzü tam entegre edilmiştir:

```text
AR-01 … AR-08  →  araştırma + D0–D8 deneyleri (tamamlandı)
AR-09          →  nihai mimari kararları (ADR-0012–0017, v1.0)
AR-10          →  L0–L9 modülleri, API/OIDC, PostgreSQL 16, kabul senaryoları ve dağıtım (tamamlandı)
TRSQL 2.0      →  F0–F11 çekirdeği + Studio V2 (`/v2/*`, 16 rotalı L0 kabuğu, 81 backend E2E + 116 frontend E2E, tamamlandı)
```

## Paketler

| Paket | Etkilediği mimari alan | Ana sorular | Çıktılar | Ablasyon |
|---|---|---|---|---|
| **AR-01** | Tüm mimari | Literatür ve mevcut sistemler; katman sınırları doğru mu? | Literatür raporu (`research/`), v0.2→v1.0 gözden geçirme | — |
| **AR-02** | Model Engine | Hangi küçük model, hangi istem biçimi? | Model karşılaştırma tablosu, `ModelAdapter` uygulamaları | D0, D1 ([rapor](../experiments/reports/d0-d1.md)) |
| **AR-03** | Turkish NLP & Schema Linking | Kural tabanlı vs. Zemberek; sözlük vs. hibrit linking; Steiner JOIN | `turkish_nlp`, `schema_linking` iyileştirmeleri, linking metrikleri | D2, D4 ([rapor](../experiments/reports/d2-d4.md)) |
| **AR-04** | RAG & Semantic Layer | BM25, BGE-M3, RRF; LSH değer araması; metrik katmanı | Retriever adayları, Recall@K + KPI şablonları | D3, D8 |
| **AR-05** | Inference Engine | llama.cpp vs. ONNX Runtime; quantization; VRAM/gecikme; thinking yönlendirme | `LlamaCppAdapter`, `ComplexityRouter`, `max_attempts=3`, `grammar_constrained=false` | D6 ([rapor](../experiments/reports/d5-d6.md)) |
| **AR-06** | Model Training & Synthetic Data | Sentetik kurumsal veri; LoRA/QLoRA, RAFT gerekli mi? | `synthetic_data/` üreticisi, T-16 hata analizi (`D7 = uygulanmadı`) | D7 ([hata analizi](../experiments/reports/d7-error-analysis.md)) |
| **AR-07** | Security, Validation & Execution | Semantik/iş kuralı doğrulaması; PostgreSQL salt okunur rol + RLS; rate limit; kimlik doğrulama | `PostgresAdapter`, L6 tamamlanması, OIDC/JWT (`ADR-0011`), saldırı seti | D5 ([rapor](../experiments/reports/d5-d6.md)) |
| **AR-08** | Evaluation & Benchmark | Metrikler, koşucular, istatistiksel test; observability | `benchmarks/` koşucuları, McNemar/bootstrap, ana ablasyon raporu | Tümü ([ablation-summary.md](../experiments/reports/ablation-summary.md)) |
| **AR-09** | Nihai mimari kararları | Hangi adaylar kalıcı? | v1.0 mimari dokümanı, [ADR-0012–0017](adr/README.md) | D8 |
| **AR-10** | Geliştirme ve entegrasyon | Ürünleştirme | Frontend (L0), dağıtım (`deployment/`), çevrimdışı kabul senaryoları | — |

## Güncel durum (v1.0.0 & TRSQL 2.0 Studio V2 — Kod & Gerçek Ölçüm Ayrımı, E-15)

| Katman / Alan | Kodda Var | Gerçek Model / PG / Veri / E2E ile Ölçüldü |
|---|---|---|
| **L1 (`api`, `auth`)** | ✅ Bearer + çevrimdışı OIDC/JWT (`PyJWT[crypto]`, `ADR-0011`), RBAC + yetenek kapıları (`capabilities.py`), rate limit (`429`), boyut kontrolü (`413`), `/v1/plan` + tam `/v2/*` Studio V2 yönlendiricisi (`studio_v2.py`), bağlantı/yönetişim/geri bildirim uçları, `TRSQLMCPServer` | ✅ `tests/unit` + `tests/security` (**218** güvenlik testi) + `tests/acceptance/` + `tests/e2e` (**81** HTTP E2E testi, ağ kapalı tam yeşil) |
| **L2 (`turkish_nlp`)** | ✅ Morfoloji ayrıştırıcı, `tr_casefold`, göreli zaman, belirsizlik tespiti, opsiyonel Zemberek kancası (`ADR-0015`) | ✅ D4 ablasyonu (`Hati-9B` + `XiYanSQL-7B` × 3 küme): `0` yanlış netleştirme, T-16'da `0/70` dil hatası |
| **L3 (`schema_linking`, `schema_intelligence`)** | ✅ `SchemaGraph` Steiner FK JOIN + `HybridSchemaLinker` (çift yönlü, `ADR-0013`) + bağlantı bazlı ER grafiği/şema önizleme (`studio_schema.py`) | ✅ D2–D8 ölçümleri: Tablo Recall `enterprise` `%98.9–%100.0`, `turspider` `%96.7`, `birdturk` `%100.0` + `/v2/connections/{id}/schema*` E2E |
| **L4 (`knowledge_base`, `rag`, `semantic_layer`)** | ✅ `BM25Retriever` + `DenseRetriever` (`bge-m3-q8_0`) + `ValueLinker` + ağırlıklı RRF (`ADR-0014`) + KPI şablonları (`ADR-0017`) + `studio_knowledge.py` / `studio_metrics.py` | ✅ D3 (`Hati-9B` `enterprise` `+25.00 pp`, `p=0.0000`) ve D8 (`ENT-097` LLM'siz ~`0.33s` SQLite + canlı PG16 `7445993.19`) |
| **L5 (`query_planner`, `prompt_engine`, `model_engine`, `sql_generator`, `orchestration`)** | ✅ `M-Schema`, `LlamaCppAdapter` + `FakeModelAdapter`, `ComplexityRouter`, sınırlı onarım (`max_attempts=3`), `grammar_constrained=false` (`ADR-0012`, `ADR-0016`), kalıcı HITL `plan_store.py` & `conversation.py` | ✅ 4 model (`Qwen3-4B`, `Arctic-7B`, `XiYanSQL-7B`, `Hati-9B`) × D0–D8 tam ölçüm + Studio V2 iki aşamalı HITL (`preview_ready` → `approved` → `completed`) canlı doğrulaması |
| **L6 (`sql_validator`, `policy_engine`)** | ✅ 8 aşamalı doğrulama (AST, tablo/sütun RBAC, tautoloji/enjeksiyon koruması, EXPLAIN/JOIN maliyeti) + `ApprovedQuery` + `export.py` PDF/CSV politikası | ✅ D5/D6/D8 güvenlik ölçümü (`E2 = %100.0 = 30/30`, `db_reached_unsafe = %0.00`) + **218/218** `pytest -m security` |
| **L7 (`execution_engine`, `database_adapters`)** | ✅ Salt okunur `SQLiteAdapter` (`query_only`, authorizer) + `PostgresAdapter` (`nl2sql_reader`, RLS, `statement_timeout`, satır sınırı) + bağlantı yönetim servisi (`studio_connections.py`) | ✅ Canlı PostgreSQL 16 (`pytest -m postgres`: 3/3 + RLS + KVKK maskeli görünümler + `30/30` DB öncesi engel) + çok kiracılı SQLite E2E |
| **L8 (`result_engine`)** | ✅ Deterministik Türkçe sayı/özet biçimlendirme + grafik önerisi (`ADR-0008`) + `dashboard.py` / `studio_dashboard.py` | ✅ Birim testler + tüm D0–D8, `test_offline_e2e.py` ve Studio V2 dashboard/CSV akışlarında doğrulandı |
| **L9 (`observability`, `benchmarks`)** | ✅ KVKK maskelemeli JSONL audit izi, `MetricsCollector`, OpenTelemetry köprüsü, `benchmarks/` D0–D8 + `studio_audit.py` / `studio_benchmarks.py` | ✅ Tüm D0–D8 `metrics.json`, [ablation-summary.md](../experiments/reports/ablation-summary.md) + Pytest tam paket (**769** geçti, `5` env-koşullu GPU/PG16 atlandı) |
| **L0 & Dağıtım (`frontend/`, `deployment/`, `synthetic_data/`)** | ✅ 16 rotalı React 18 + TypeScript Studio V2 (`StudioShell`, `/overview`–`/settings`, dual `/v1`+`/v2`), Docker Compose, SHA-256 doğrulama, 28 tablolu sentetik ERP üreticisi | ✅ Frontend **64** Vitest birim + **116** Vitest E2E + `tsc` + `vite build` temiz; Playwright ile canlı Vite+FastAPI doğrulandı (GPU/PG16 canlı smoke v1.0 koşularında doğrulandı) |

## Agent ile çalışma

AR-10'da her atomik görev, `.github/ISSUE_TEMPLATE/work-package.md` biçiminde bir issue
olur: tek modül, net girdi/çıktı sözleşmesi, ölçülebilir kabul kriteri ve kapatıcı gate.
Agent'lar [AGENTS.md](../AGENTS.md) kurallarıyla çalışır.
