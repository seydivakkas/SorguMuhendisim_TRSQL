# Değişiklik Günlüğü

## [1.0.0] — 2026-11-30

### Eklendi ve Karara Bağlandı (AR-01–AR-10 · T-01–T-21)
- **AR-09 Mimari Kararları (ADR-0010 güncellemesi ve ADR-0012–0017):**
  - Model & nicemleme: `Hati-Glint-SQL-9B-v1` (`Q4_K_M`, `ctx=5120`) kurumsalda (%37.50 EX), `XiYanSQL-QwenCoder-7B-2504` (`Q5_K_M`, `ctx=8192`) hızlı genel sorgularda (`turspider` D6 %78.00 / D8 %74.00, `birdturk` D8 %30.00) seçildi (`llama.cpp`, `q8_0` KV cache, `M-Schema`).
  - L3/L4/L2 kararları: `HybridSchemaLinker` + `SchemaGraph` Steiner FK, `BM25` + `bge-m3-q8_0` + `ValueLinker` (RRF, zorunlu FAISS yok), saf Python morfoloji ayrıştırıcısı (zorunlu JVM/Zemberek yok).
  - L5/L6/D7–D8 kararları: `ComplexityRouter` + `max_attempts=3` + `grammar_constrained=false`; T-16 hata analizinde `0/70 türkçe_lehçe` hatası sonrası `D7 = uygulanmadı`; D8'de Türkçe ERP KPI şablonları (`backend/semantic_layer/templates.py`) varlık-uyumu/grup korumalarıyla etkinleştirildi.
- **Güvenlik ve Kimlik Doğrulama:**
  - Çevrimdışı OIDC/JWT (`PyJWT[crypto]`, `ADR-0011`), RBAC çok-şemalı kapsamlama (`T-05`), L1 kayan pencere rate limit (`429`) ve giriş koruması (`screen_question_security`, `T-15`).
  - PostgreSQL 16 (`PostgresAdapter`, `nl2sql_reader`, RLS kiracı izolasyonu, KVKK maskeli görünümler, `statement_timeout`, CI `postgres-integration` + yerel `pytest -m postgres`).
- **Arayüz, Dağıtım ve Çevrimdışı E2E:**
  - FastAPI API + `/v1/plan` HITL önizleme + çevrimdışı MCP sunucusu + React/TypeScript L0 arayüzü.
  - Docker Compose dağıtım paketi, SHA-256 model manifest doğrulama, 28 tablolu sentetik ERP üreticisi (`synthetic_data/`), 30 kabul senaryosu (`tests/acceptance/`) ve `socket.connect` yasaklı `test_offline_e2e.py`.
  - D0–D8 ana ablasyon raporu (`experiments/reports/ablation-summary.md`) ve McNemar / %95 eşli bootstrap istatistiksel doğrulamaları.

## [0.2.0] — 2026-11-27

### Eklendi
- TRSQL Architecture v0.2 (Research Candidate) dokümantasyonu: L0–L9 katmanları, istek yaşam
  döngüsü, veri sözleşmeleri, modül haritası.
- ADR-0001–0010, 10 tasarım ilkesi, güvenlik politikası, değerlendirme planı (D0–D8),
  yol haritası (AR-01–AR-10).
- AGENTS.md / CLAUDE.md agent kuralları, katkı rehberi.
- Modular monolith `backend/` iskeleti: Pydantic sözleşmeleri, portlar (`ModelAdapter`,
  `DatabaseAdapter`), L1–L9 temel uygulamaları, salt okunur SQLite adaptörü.
- Modül sınırı denetleyicisi, unit/security/integration/architecture testleri, CI.
