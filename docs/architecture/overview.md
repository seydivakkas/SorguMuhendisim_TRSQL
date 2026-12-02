# TRSQL Mimari Genel Bakış — v2.0 (Modular Stack & Studio V2)

> **Durum:** v1.0 modüler çekirdek (`AR-01–AR-10`) tamamlandı ve **TRSQL 2.0 (Studio V2)**
> ile fail-closed yetkilendirme, yetenek (capability) kapıları, iki aşamalı HITL
> plan/onay/yürütme akışı ve 16 rotalı React + TypeScript Studio arayüzü uçtan uca
> entegre edildi.

## 1. Vizyon

TRSQL yalnızca Türkçe metni SQL'e çeviren bir uygulama değildir. **Türkçe doğal dil
ile kurumsal veritabanları arasında güvenli, açıklanabilir ve yerel çalışan bir veri
erişim platformudur.**

Hedef sistem:

- Türkçeyi anlar (morfoloji, ekler, göreli zaman ifadeleri),
- küçük modellerle (3B–9B, 4-bit) düşük donanımda çalışır,
- kurumsal iş kurallarına hâkimdir,
- güvenliği tasarımın başında ele alır.

Bu mimaride **yapay zekâ modeli sistemin tamamı değil, sistemin içindeki değiştirilebilir
bir bileşendir.** Modelin yapamayacağı ya da yapmaması gereken her şey (yetkilendirme,
iş kuralı tanımı, sayısal hesaplama, veritabanı erişimi) deterministik katmanlara aittir.

### Sürümler

| Sürüm | Ad | Açıklama |
|---|---|---|
| v0.1 | Başlangıç mimarisi | Üç diyagramdaki klasik LLM tabanlı Text-to-SQL akışı (Gateway → Schema Analyzer → LLM → Validator → DB). |
| v0.2 | Research Candidate | Bağımsız katmanlara ayrılmış L0–L9 iskeleti ve AR-01–AR-08 araştırma zemini. |
| v1.0 | Modular Stack | AR-01–AR-10 bileşenleri (hibrit linking, BM25+Dense+RRF RAG, semantik KPI şablonları, `ComplexityRouter` + oylama, 8 aşamalı L6 doğrulama, PostgreSQL/SQLite, FastAPI + MCP, OpenTelemetry köprüsü, temel React çalışma alanı) tamamlandı. |
| **v2.0** | **Studio V2 (Bu doküman)** | **`backend/api/studio_v2.py` (`/v2/*`), `backend/core/studio_contracts.py`, yetenek tabanlı RBAC (`backend/auth/capabilities.py`), kalıcı HITL plan/onay/yürütme (`plan_store.py`), yönetişim/denetim/benchmark servisleri (`orchestration/studio_*.py`) ve 16 rotalı Studio V2 arayüzü (`frontend/`) tam entegre edildi.** |

### Referans donanım

| Bileşen | Değer |
|---|---|
| GPU | RTX 4070 Laptop, 8 GB VRAM (net bütçe ≈ 6,8 GB) |
| RAM | 32 GB |
| İşletim sistemi | Windows (geliştirme), Linux (dağıtım adayı) |

Bütün model ve çalışma zamanı kararları bu donanımda ölçülür (bkz. [değerlendirme planı](../evaluation/evaluation-plan.md)).

## 2. v0.1 bileşenlerinin değerlendirilmesi

| Bileşen | Karar | Açıklama | v0.2 karşılığı |
|---|---|---|---|
| FastAPI Gateway | Korunmalı | Sistemin API giriş noktası. | L1 `api` |
| Schema Analyzer | Genişletilmeli | Tabloların yanında ilişkileri, veri türlerini ve anlamlarını bilmeli. | `schema_intelligence` + L3 `schema_linking` |
| LLM SQL Generator | Yeniden düzenlenmeli | Model, istem hazırlama ve RAG birbirinden ayrılmalı. | L5 `query_planner`, `prompt_engine`, `model_engine`, `sql_generator` |
| Prompt Engineering | Korunmalı | Dinamik istem oluşturma motoruna dönüştürülmeli. | L5 `prompt_engine` |
| Few-Shot | Korunmalı | Soruya uygun örnekleri otomatik seçmeli. | L4 `rag` (dinamik örnek seçimi) |
| RAG | Genişletilmeli | Bağımsız kurumsal bilgi katmanı olmalı. | L4 `knowledge_base`, `rag`, `semantic_layer` |
| SQL Validator | Genişletilmeli | Sözdizimi, anlam, şema, yetki ve maliyet denetimi yapmalı. | L6 `sql_validator` + `policy_engine` |
| Error Feedback Loop | Sınırlandırılmalı | Sonsuz döngüye veya güvenlik ihlaline izin vermemeli. | `orchestration` (ADR-0005, ADR-0006) |
| PostgreSQL / SQLite | Korunmalı | Veritabanı adaptörleri üzerinden kullanılmalı. | `database_adapters` |
| Auth & RBAC | Yeniden konumlandırılmalı | Şema bilgisi alınmadan önce yetkilendirme yapılmalı. | L1 `auth` (ADR-0004) |
| Audit Logs | Genişletilmeli | Bütün sorgu yaşam döngüsünü izlemeli. | L9 `observability` |
| Result Explanation | Korunmalı | Gerçek sorgu sonuçlarını tablo, grafik ve Türkçe açıklamaya dönüştürmeli. | L8 `result_engine` |

## 3. Katman diyagramı

```mermaid
flowchart TB
    L0["L0 Client Layer<br/>React + TypeScript"]
    L1["L1 API & Security Gateway<br/>FastAPI · AuthN · RBAC · rate limit"]
    L2["L2 Turkish NLP Intelligence<br/>intent · varlık · zaman · sıralama · limit"]
    L3["L3 Schema Linking Intelligence<br/>Schema Graph · PK/FK · JOIN path"]
    L4["L4 Enterprise RAG & Semantic Layer<br/>iş kuralları · metrikler · few-shot"]
    L5["L5 SQL Generation Intelligence<br/>planner · prompt · ModelAdapter"]
    L6["L6 SQL Verification & Security<br/>8 kontrol · policy engine"]
    L7["L7 Database Execution Engine<br/>salt okunur · zaman aşımı · satır sınırı"]
    L8["L8 Result Intelligence<br/>tablo · grafik · Türkçe açıklama"]
    L9["L9 Evaluation & Observability<br/>audit · metrikler · benchmark"]
    DB[("PostgreSQL / SQLite")]

    L0 --> L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> L7 --> L8 --> L0
    L7 --> DB
    L6 -. "düzeltilebilir hata (bütçeli)" .-> L5
    L1 -. "kapsamlı şema (RBAC)" .-> L3
    L9 -. izler .- L1 & L5 & L6 & L7
```

Model (L5 içindeki `model_engine`) ile veritabanı arasında **hiçbir ok yoktur.**
Veritabanına giden tek yol L6 onayı → L7'dir.

## 4. Katmanların görevleri

### L0 — Client Layer

Kullanıcının sistemi kullandığı çevrimdışı-ilk React + TypeScript arayüzüdür (`frontend/`, React 18.3, TypeScript 5.6, Vite 5.4; haricî CDN bağımlılığı yoktur).

- **Ortak Studio Kabuğu (`frontend/src/shell/`):** `StudioShell`, `TopBar` (API sağlık rozeti, bağlantı seçici, Bearer Token oturumu, yüksek kontrast anahtarı), `LeftNav` (6 gezinme grubu: *Genel, Sorgulama, Veri & Semantik, Analitik, Araştırma, Yönetim*) ve `403`/`404` durum görünümleri (`StatusViews`).
- **Yetenek Kapılı 16 Rota (`frontend/src/router/routes.ts` & `features/`):** `/overview`, `/workspace`, `/sql`, `/history`, `/connections`, `/schema/explorer`, `/schema/graph`, `/knowledge`, `/metrics-catalog`, `/dashboard`, `/benchmark`, `/experiments/compare`, `/runtime`, `/security`, `/audit`, `/settings`.
- **Çift Modlu Sorgu Akışı (`WorkspaceFeature`):** Oturum açılmadan `/v1/plan` → HITL tablo önizleme → `/v1/query`; Bearer Token ile oturum açıldığında ise `POST /v2/plans` (`preview_ready`) → `POST /v2/plans/{plan_id}/approve` (`approved`) → `POST /v2/plans/{plan_id}/execute` (`completed`) ve belirsiz sorularda `POST /v2/sessions/{session_id}/turns` HITL netleştirme yaşam döngüsü.
- **Deterministik Görselleştirme ve Güvenli Dışa Aktarım:** Yalnız sunucu sonuçlarını işleyen SVG grafikler (`ResultChart`), Türkçe sayı biçimli tablo (`ResultTable`), UTF-8 BOM + formül enjeksiyonu korumalı CSV dışa aktarımı ve salt-okunur SQL görüntüleyici (`SqlViewer`). Kırpılmış (`truncated`) dashboard bileşenlerinde yanıltıcı dışa aktarım kilitlenir.

L0 hiçbir güvenlik kararı vermez; yetenek kontrolü yalnız menü görünürlüğü içindir — her kontrol sunucu tarafında (`L1`, `L6`, `L7`) yeniden uygulanır.

### L1 — API & Security Gateway

Kullanıcının kim olduğunu ve hangi verilere erişebileceğini belirler.
**Bu katman diğer bütün katmanlardan önce çalışır.**

- **FastAPI Uçları (`backend/api`):**
  - Çekirdek sorgu, bağlantı, yönetişim ve geri bildirim uçları (`app.py`, `connections.py`, `governance.py`, `feedback.py`) + yerel `mcp_server.py`
  - **Studio V2 Yönlendiricisi (`studio_v2.py`, `/v2/*`):** `/auth/me`, `/plans` (`approve`, `execute`), `/sessions/{session_id}/turns`, `/connections` (`select`, `schema`, `schema/graph`), `/sql/explain`, `/sql/validate`, `/knowledge` (`transition`), `/metrics-catalog` (`activate`), `/runtime` (`swap`), `/security/policies`, `/security/roles/{role}/max-rows`, `/benchmarks` (`cancel`), `/experiments/compare`, `/audit`, `/metrics`, `/dashboard` (`drilldown`), `/exports`, `/history`, `/settings/release` (`approve`, `rollback`)
- **Authentication, Yetenekler & RBAC (`backend/auth`):** `oidc.py` (çevrimdışı JWKS doğrulama), `provider.py` (`HashedTokenAuthProvider` / `StaticAuthProvider`), `capabilities.py` (rol/yetenek çözünürlüğü), `policies.py` ve `scoping.py` / `schema_scope.py`
- **İstek Sınırlama & Güvenlik:** Hız sınırlama (`rate_limit.py`, HTTP 429), yük boyutu denetimi (`413`), fail-closed başlangıç (`bootstrap.py`), kullanıcı ve kurum (`tenant`) izolasyonu → `AuthContext`

Çıktısı `AuthContext` ve **kapsamlı şema**dır: `auth.scope_schema()` kullanıcının
göremeyeceği tablo, sütun ve FK ilişkilerini şemadan çıkarır. Sonraki katmanlar yalnızca
bu kapsamlı şemayı görür (ADR-0004).

### L2 — Turkish NLP Intelligence

v0.1'de eksik olan en önemli katmanlardan biridir. Türkçe soruyu modelden önce
anlamlandırır; böylece küçük dil modeli bütün dilsel problemleri tek başına çözmek
zorunda kalmaz.

Örnek soru: *Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?*

| Bileşen | Çıkarılan bilgi | `ParsedQuestion` alanı |
|---|---|---|
| Intent | Sıralama | `intent = RANKING` |
| Entity | Bayi | `mentions[kind=ENTITY]` |
| Location | Trabzon | `mentions[kind=LOCATION]` |
| Temporal Expression | Geçen ay | `temporal = [2026-10-01, 2026-11-01)` |
| Metric | Satış | `mentions[kind=METRIC]` |
| Sorting | Azalan | `sort = DESC` |
| Limit | 5 | `limit = 5` |

Bu örnek `tests/unit/test_turkish_nlp.py` içinde birebir test edilir.

Sorumluluklar: Türkçe büyük/küçük harf dönüşümü (`I→ı`, `İ→i`), kesme işaretli eklerin
ayrılması (`Trabzon'daki`), kök bulma (`bayimiz → bayi`), göreli zaman çözümleme,
sayı sözcükleri (`beş → 5`), **belirsizlik tespiti** (ör. "iyi bayiler" → hangi ölçüt?).
Temel sürüm kural tabanlıdır; Zemberek/morfolojik analiz AR-03'te değerlendirilir.

### L3 — Schema Linking Intelligence

Kullanıcının kelimelerini gerçek veritabanı yapısıyla eşleştirir.

| Türkçe ifade | Şema nesnesi |
|---|---|
| Bayi | `dealers` |
| Satış | `sales` |
| Şehir | `dealers.city` |
| Satış tarihi | `sales.sale_date` |
| Satış tutarı | `sales.total_amount` |

Bileşenler: Schema Graph (`schema_intelligence`), PK/FK ilişkileri, hibrit arama
(sözlük + gömme, AR-03), JOIN path discovery (Steiner ağacı yaklaşımı), sütun eşleştirme.
Çıktı: `LinkedSchema` (tablolar, eşleşmeler + skor, JOIN yolu).

### L4 — Enterprise RAG & Semantic Layer

Veritabanının teknik yapısından çok **kurumun nasıl çalıştığını** öğretir.

| Kurumsal kavram | İş kuralı (örnek) |
|---|---|
| Aktif müşteri | Son 90 günde alışveriş yapan müşteri |
| Net satış | Satış tutarı − iade tutarı |
| Başarılı bayi | Hedefinin en az %100'üne ulaşan bayi |
| Kârlılık | Gelir − maliyet |
| Geçerli sipariş | İptal edilmemiş sipariş |

> Bunlar örnek kurallardır. **Gerçek tanımlar kurum tarafından belirlenir ve onaylanır.**
> Onaylanmamış (`approved = false`) kurallar hiçbir zaman isteme girmez.

- **RAG** (`rag`): soruyla ilgili kuralları ve few-shot örneklerini bulur
  (aday: BM25 + FAISS/BGE-M3, RRF füzyonu — AR-04).
- **Semantic Layer** (`semantic_layer`): onaylanmış metriklerin nasıl hesaplanacağını
  sürümlü `MetricDefinition` olarak standartlaştırır. Model her sorguda iş kuralı uydurmaz.
- **Knowledge Base** (`knowledge_base`): kural, metrik ve örneklerin kaynağı.

Çıktı: `KnowledgeContext`.

### L5 — SQL Generation Intelligence

```
Query Planner → Context Builder → Dynamic Few-Shot Selection → Prompt Builder → Local LLM Engine → SQL Candidate
```

| Adım | Modül | Çıktı |
|---|---|---|
| Query Planner | `query_planner` | `QueryPlan` |
| Context Builder + Few-Shot | `orchestration.KnowledgeAssembler`, `rag` | `KnowledgeContext` |
| Prompt Builder | `prompt_engine` | `PromptBundle` (sürümlü şablon, M-Schema benzeri) |
| Local LLM Engine | `model_engine` (`ModelAdapter`) | ham metin |
| SQL Candidate | `sql_generator` | `SQLCandidate` (güvenilmeyen girdi) |

`ModelAdapter` arayüzü sayesinde Qwen, Gemma, Llama veya başka bir model kullanıldığında
sistemin diğer parçaları değişmez (ADR-0003). Aday modeller: Hati-Glint-SQL-9B,
Arctic-Text2SQL-R1-7B, XiYanSQL-QwenCoder-7B (4-bit GGUF, AR-02).

### L6 — SQL Verification & Security

"Geçerli SQL?" kontrolü tek başına yeterli değildir. SQL sözdizimsel olarak doğru olup
yanlış veriyi hesaplayabilir ya da kullanıcının yetkisini aşabilir.

| Kontrol | Amaç | Hata şiddeti | Durum |
|---|---|---|---|
| Syntax Validation | SQL yazımı doğru mu? | REPAIRABLE | ✅ uygulandı |
| AST Validation | Sorgunun yapısı izinli mi? (yalnız SELECT, DDL/DML yok) | SECURITY | ✅ uygulandı |
| Schema Validation | Tablolar ve sütunlar gerçekten var mı? | REPAIRABLE | ✅ uygulandı |
| Semantic Validation | Kullanıcının istediği işlem yapılıyor mu? | REPAIRABLE | ✅ uygulandı |
| Authorization | Kullanıcı bu verilere erişebilir mi? | SECURITY | ✅ uygulandı |
| Business Rule Validation | Kurum kuralları uygulanmış mı? | REPAIRABLE | ✅ uygulandı |
| Cost Validation | Sorgu aşırı kaynak tüketir mi? (JOIN sayısı, kartezyen, EXPLAIN) | REPAIRABLE | ✅ uygulandı |
| Injection Protection | Zararlı girdi/komut var mı? (çoklu ifade, yasaklı fonksiyon) | SECURITY | ✅ uygulandı |

SQLGlot AST ve dialect analizi için kullanılır, **ancak tek başına güvenlik garantisi
sağlamaz.** Yetkilendirme, parametre bağlama ve minimum erişim yetkisi modelden bağımsız
olarak veritabanı katmanında da uygulanır (ADR-0007, derinlemesine savunma).

`policy_engine`, ONAYLI rapordan `ApprovedQuery` üretir (satır sınırı, zaman aşımı).
`ApprovedQuery` onaylanmamış bir rapordan **oluşturulamaz** (Pydantic doğrulayıcısı).

### L7 — Database Execution Engine

**Modelin veritabanına doğrudan erişimi yoktur.** Veritabanına yalnızca kontrollü
`execution_engine` erişir ve yalnızca `ApprovedQuery` kabul eder.

- Salt okunur roller / bağlantılar
- Satır ve sütun erişim politikaları (PostgreSQL RLS adayı)
- İzinli fonksiyonlar
- Sorgu zaman aşımı (PostgreSQL `statement_timeout`, SQLite progress handler)
- Sonuç satır sınırı

SQLite adaptörü bugün dört katmanlı korumayla çalışır: `mode=ro`, `PRAGMA query_only`,
yalnız SELECT/READ'e izin veren *authorizer*, zaman aşımı + satır sınırı.

### L8 — Result Intelligence

SQL sonucunu anlaşılır bir rapora dönüştürür.

> **Trabzon — En çok satış yapan 5 bayi** (temsili veri)
> Geçen ayın satış tutarına göre
>
> | Bayi | Satış |
> |---|---|
> | Bayi A | 1.250.000 TL |
> | Bayi B | 980.000 TL |
> | Bayi C | 820.000 TL |
> | Bayi D | 640.000 TL |
> | Bayi E | 510.000 TL |
>
> Bayi A, 1.250.000 TL satış tutarıyla ilk sırada yer almaktadır.

Rapor ayrıca SQL sorgusunu, kullanılan metrik tanımını (`net_sales@v1`) ve veri kaynağını
gösterir. **Sayısal değerler model tarafından uydurulmaz**; doğrudan sorgu sonucundan
veya deterministik hesaplama motorundan alınır (ADR-0008). Türkçe sayı biçimi:
`1.250.000,50`.

### L9 — Evaluation & Observability

Sistemin bütün bileşenlerini izler.

| Metrik | Ölçülen özellik |
|---|---|
| Execution Accuracy | SQL sonucunun doğruluğu |
| Schema Linking Accuracy | Doğru tablo ve sütun seçimi |
| Retrieval Recall@K | RAG bilgi getirme başarısı |
| Valid SQL Rate | Geçerli SQL üretme oranı |
| Latency | Yanıt süresi |
| VRAM / RAM Usage | Donanım tüketimi |
| Security Violation Rate | Güvenlik ihlalleri |
| Retry Rate | Yeniden üretim ihtiyacı |

Her istek için her aşamada bir `AuditEvent` yazılır. Audit kayıtlarında hassas veriler,
erişim anahtarları ve kişisel bilgiler (TCKN, e-posta, telefon, IBAN, kart) **maskelenir**.
OpenTelemetry dışa aktarımı `observability` modülünde opsiyonel köprü olarak uygulanmıştır.

## 5. Modular Monolith

Başlangıçta **Modular Monolith** tercih edilir (ADR-0001).

| Özellik | Modular Monolith | Microservices |
|---|---|---|
| Geliştirme kolaylığı | Yüksek | Daha düşük |
| Donanım tüketimi | Genellikle daha düşük | Genellikle daha yüksek |
| Debug işlemleri | Kolay | Karmaşık |
| Dağıtım | Tek uygulama | Birden fazla servis |
| Bağımsız ölçeklendirme | Sınırlı | Yüksek |
| TRSQL başlangıç aşaması | **Uygun** | Gereksiz karmaşıklık oluşturabilir |

Bütün modüller bağımsız veri sözleşmelerine sahiptir ama tek backend sürecinde çalışır.
Sınırlar `backend/boundaries.toml` ile tanımlanır ve CI'da denetlenir. İleride gerçekten
ihtiyaç duyulursa (ör. model sunucusunun ayrı GPU makinesine taşınması) bir modül,
sözleşmesi değişmeden bağımsız servise ayrılabilir.

Ayrıntılar: [modül haritası](module-map.md) · [veri sözleşmeleri](data-contracts.md) ·
[istek yaşam döngüsü](request-lifecycle.md)

## 6. Projeyi ayıran özellikler

- Turkish Linguistic Intelligence
- Graph-based Schema Linking
- Enterprise RAG & Semantic Intelligence
- Hardware-aware Small Language Models
- Multi-stage SQL Verification
- Scientific Benchmark & Evaluation

## 7. Teknoloji yığını (karara bağlanan v1.0 bileşenleri — ADR-0012–0017)

| Alan | Kesinleşen teknoloji / modül | İlgili ADR / Paket |
|---|---|---|
| Backend | Python ≥ 3.11 + FastAPI (`app.py`, `studio_v2.py`) + çevrimdışı MCP adaptörü | AR-07, AR-10, Studio V2 |
| Kimlik Doğrulama | Çevrimdışı OIDC / JWT (`PyJWT[crypto]`, yerel JWKS) + RBAC + Yetenek (`capabilities.py`) | [ADR-0011](../adr/0011-offline-oidc-jwt-auth.md) |
| Frontend | React 18.3 + TypeScript 5.6 + Vite 5.4 (`frontend/`, 16 rotalı `StudioShell` + SVG grafikler) | AR-10, Studio V2 |
| Veri sözleşmeleri | Pydantic v2 (`backend/core/contracts.py`, `studio_contracts.py`) | F0, Studio V2 |
| Veritabanı erişimi | `DatabaseAdapter` portu (`SQLiteAdapter`, `PostgresAdapter`) | AR-07 |
| Kurumsal veritabanı | PostgreSQL 16 (salt okunur `nl2sql_reader` + RLS + KVKK maskeleme + `statement_timeout`) | AR-07 |
| Yerel test veritabanı | SQLite (`mode=ro`, `query_only`, authorizer) | — |
| Yerel LLM & Nicemleme | `LlamaCppAdapter` (`Hati-Glint-SQL-9B-v1` Q4_K_M & `XiYanSQL-QwenCoder-7B-2504` Q5_K_M, `q8_0` KV cache, `M-Schema`) + `FakeModelAdapter` | [ADR-0012](../adr/0012-model-selection-and-quantization.md) |
| Adaptif yönlendirme | `ComplexityRouter` (`DIRECT`/`THINKING`) + sınırlı onarım (`max_attempts=3`) + `grammar_constrained=false` | [ADR-0016](../adr/0016-adaptive-routing-bounded-retry-and-no-gbnf.md) |
| Türkçe NLP | Saf Python morfoloji ayrıştırıcısı + opsiyonel Zemberek kancası (zorunlu JVM yok) | [ADR-0015](../adr/0015-rule-based-turkish-nlp-over-zemberek.md) |
| Schema Graph & Linking | `SchemaGraph` (Steiner FK) + `HybridSchemaLinker` (çift yönlü) | [ADR-0013](../adr/0013-hybrid-schema-linking.md) |
| SQL AST | SQLGlot (8 aşamalı doğrulama + `PolicyEngine`) | [ADR-0007](../adr/0007-defense-in-depth-sql-security.md) |
| Çoklu RAG & Değerler | `BM25Retriever` + `DenseRetriever` (`bge-m3-q8_0`) + `ValueLinker` (MinHash-LSH) + Ağırlıklı RRF (zorunlu FAISS yok) | [ADR-0014](../adr/0014-hybrid-rag-and-no-mandatory-faiss.md) |
| Semantik Katman & Eğitim | Deterministik KPI şablonları (`D8`) · `D7` ince ayarı `uygulanmadı` (`synthetic_data/` eval-izole) | [ADR-0017](../adr/0017-no-d7-finetune-and-deterministic-kpi-templates.md) |
| Test altyapısı | Pytest (`unit`, `security`, `integration`, `e2e`, `architecture`, `postgres`, `gpu`) + `mypy --strict` + `ruff` + Vitest (`unit` + `e2e`) | — |
| Benchmark & Observability | `benchmarks/` D0–D8 koşucuları + `MetricsCollector` + Studio V2 denetim/kıyaslama servisleri (`orchestration/studio_*.py`) | AR-08, Studio V2 |
| Dağıtım | `deployment/` (Docker Compose + model SHA-256 doğrulama + `frontend/nginx.conf`) | AR-10 |
