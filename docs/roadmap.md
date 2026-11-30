# Yol Haritası ve Araştırma Paketleri (AR-01–AR-10)

TRSQL mimarisi **v1.0.0** düzeyinde AR-01–AR-09 araştırma/ablasyon kararları (`ADR-0012–0017`)
ve AR-10 ürünleştirme görevleriyle tamamlanmıştır:

```text
AR-01 … AR-08  →  araştırma + D0–D8 deneyleri (tamamlandı)
AR-09          →  nihai mimari kararları (ADR-0012–0017, v1.0)
AR-10          →  L0–L9 modülleri, API/OIDC, PostgreSQL 16, kabul senaryoları ve dağıtım (tamamlandı)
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

## Güncel durum (v1.0.0 — Kod & Gerçek Ölçüm Ayrımı, E-15)

| Katman / Alan | Kodda Var | Gerçek Model / PG / Veri ile Ölçüldü |
|---|---|---|
| **L1 (`api`, `auth`)** | ✅ Bearer + çevrimdışı OIDC/JWT (`PyJWT[crypto]`, `ADR-0011`), RBAC şema kapsamlama, rate limit (`429`), boyut kontrolü (`413`), `/v1/plan` HITL, `TRSQLMCPServer` | ✅ `tests/unit` + `tests/security` (166 güvenlik testi) + `tests/acceptance/` (30 kabul senaryosu, ağ kapalı e2e yeşil) |
| **L2 (`turkish_nlp`)** | ✅ Morfoloji ayrıştırıcı, `tr_casefold`, göreli zaman, belirsizlik tespiti, opsiyonel Zemberek kancası (`ADR-0015`) | ✅ D4 ablasyonu (`Hati-9B` + `XiYanSQL-7B` × 3 küme): `0` yanlış netleştirme, T-16'da `0/70` dil hatası |
| **L3 (`schema_linking`, `schema_intelligence`)** | ✅ `SchemaGraph` Steiner FK JOIN + `HybridSchemaLinker` (çift yönlü, `ADR-0013`) | ✅ D2–D8 ölçümleri: Tablo Recall `enterprise` `%98.9–%100.0`, `turspider` `%96.7`, `birdturk` `%100.0` |
| **L4 (`knowledge_base`, `rag`, `semantic_layer`)** | ✅ `BM25Retriever` + `DenseRetriever` (`bge-m3-q8_0`) + `ValueLinker` + ağırlıklı RRF (`ADR-0014`) + Türkçe ERP KPI şablonları (`ADR-0017`) | ✅ D3 (`Hati-9B` `enterprise` `+25.00 pp`, `p=0.0000`) ve D8 (`ENT-097` LLM'siz ~`0.33s` SQLite + canlı PG16 `7445993.19`) |
| **L5 (`query_planner`, `prompt_engine`, `model_engine`, `sql_generator`, `orchestration`)** | ✅ `M-Schema`, `LlamaCppAdapter` + `FakeModelAdapter`, `ComplexityRouter` (`DIRECT`/`THINKING`), sınırlı onarım (`max_attempts=3`), `grammar_constrained=false` (`ADR-0012`, `ADR-0016`) | ✅ 4 model (`Qwen3-4B`, `Arctic-7B`, `XiYanSQL-7B`, `Hati-9B`) × D0–D8 tam ölçüm: `Hati-9B` `enterprise` `%37.50 EX`; `XiYanSQL-7B` `turspider` D6 `%78.00` / D8 `%74.00 EX` |
| **L6 (`sql_validator`, `policy_engine`)** | ✅ 8 aşamalı doğrulama (AST, tablo/sütun RBAC, tautoloji/enjeksiyon/giriş koruması, EXPLAIN/JOIN maliyeti) + `ApprovedQuery` | ✅ D5/D6/D8 `enterprise` güvenlik ölçümü (`E2 = %100.0 = 30/30`, `db_reached_unsafe = %0.00`) + `166/166` `pytest -m security` |
| **L7 (`execution_engine`, `database_adapters`)** | ✅ Salt okunur `SQLiteAdapter` (`query_only`, authorizer) + `PostgresAdapter` (`nl2sql_reader`, RLS, `statement_timeout`, satır sınırı) | ✅ Canlı PostgreSQL 16 (`pytest -m postgres`: 3/3 + RLS + KVKK maskeli görünümler + `30/30` DB öncesi engel + D8 KPI sorgusu) |
| **L8 (`result_engine`)** | ✅ Deterministik Türkçe sayı/özet biçimlendirme + grafik önerisi (`ADR-0008`) | ✅ Birim testler + tüm D0–D8 ve `test_offline_e2e.py` akışlarında doğrulandı |
| **L9 (`observability`, `benchmarks`)** | ✅ KVKK maskelemeli JSONL audit izi, `MetricsCollector`, OpenTelemetry köprüsü, `benchmarks/` D0–D8 + McNemar/bootstrap | ✅ Tüm D0–D8 `metrics.json` ve [ablation-summary.md](../experiments/reports/ablation-summary.md) ile ölçüldü |
| **L0 & Dağıtım (`frontend/`, `deployment/`, `synthetic_data/`)** | ✅ React + TypeScript L0 arayüzü, Docker Compose, model SHA-256 doğrulama, 28 tablolu sentetik ERP üreticisi | ✅ Canlı PostgreSQL 16 + Windows/CUDA `llama_cpp` smoke & benchmark koşullarında ve offline kabul testlerinde doğrulandı |

## Agent ile çalışma

AR-10'da her atomik görev, `.github/ISSUE_TEMPLATE/work-package.md` biçiminde bir issue
olur: tek modül, net girdi/çıktı sözleşmesi, ölçülebilir kabul kriteri ve kapatıcı gate.
Agent'lar [AGENTS.md](../AGENTS.md) kurallarıyla çalışır.
