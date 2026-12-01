# Mimari Karar Kayıtları (ADR)

Her önemli mimari karar burada kayıt altına alınır. Bir kararı değiştirmek için eski ADR
silinmez; yeni bir ADR yazılır ve eskisi `Yerini aldı: ADR-XXXX` olarak işaretlenir.

| No | Başlık | Durum |
|---|---|---|
| [0001](0001-modular-monolith.md) | Modular Monolith | Kabul edildi |
| [0002](0002-offline-first-on-prem.md) | Offline-first ve on-prem çalışma (KVKK) | Kabul edildi |
| [0003](0003-model-agnostic-model-adapter.md) | Modelden bağımsızlık: `ModelAdapter` | Kabul edildi |
| [0004](0004-rbac-before-schema-and-no-model-db-access.md) | RBAC şemadan önce; model veritabanına erişemez | Kabul edildi |
| [0005](0005-reject-security-violations.md) | Güvenlik ihlalleri reddedilir, yeniden denenmez | Kabul edildi |
| [0006](0006-bounded-retry-budget.md) | Sınırlı yeniden deneme bütçesi | Kabul edildi |
| [0007](0007-defense-in-depth-sql-security.md) | SQL güvenliğinde derinlemesine savunma (SQLGlot yetmez) | Kabul edildi |
| [0008](0008-deterministic-numbers-in-results.md) | Sonuç sayıları deterministik; model sayı üretmez | Kabul edildi |
| [0009](0009-dataset-licensing.md) | Veri kümesi lisansları; BIRDTurk yalnız değerlendirme | Kabul edildi |
| [0010](0010-technology-candidates-decided-by-benchmarks.md) | Teknoloji yığını aday; AR-09'da karara bağlandı | Karara bağlandı (ADR-0012–0017) |
| [0011](0011-offline-oidc-jwt-auth.md) | Çevrimdışı OIDC / JWT doğrulaması (`PyJWT[crypto]`) | Kabul edildi |
| [0012](0012-model-selection-and-quantization.md) | Yerel model seçimi (`Hati-9B` + `XiYanSQL-7B`), nicemleme ve M-Schema | Kabul edildi |
| [0013](0013-hybrid-schema-linking.md) | Hibrit şema bağlama (`HybridSchemaLinker` + Steiner FK) | Kabul edildi |
| [0014](0014-hybrid-rag-and-no-mandatory-faiss.md) | Çoklu RAG (`BM25` + `bge-m3-q8_0` + `ValueLinker` RRF, FAISS'siz) | Kabul edildi |
| [0015](0015-rule-based-turkish-nlp-over-zemberek.md) | Türkçe NLP: saf Python morfoloji ayrıştırıcısı (opsiyonel Zemberek kancası) | Kabul edildi |
| [0016](0016-adaptive-routing-bounded-retry-and-no-gbnf.md) | Adaptif yönlendirme, sınırlı onarım (`max_attempts=3`) ve `grammar_constrained=false` | Kabul edildi |
| [0017](0017-no-d7-finetune-and-deterministic-kpi-templates.md) | D7 ince ayar kararı (`uygulanmadı`) ve D8 deterministik KPI şablonları | Kabul edildi |
| [0018](0018-production-fail-closed-and-connection-registry.md) | Üretim konfigürasyonu fail-closed ve bağlantı sahipliği zorunluluğu | Önerildi |
| [0019](0019-local-deterministic-pdf-renderer.md) | Yerel deterministik PDF analitik rapor üreticisi | Kabul edildi |

Yeni ADR için [şablon](template.md) kullanılır. ADR'ler Türkçe yazılır.
