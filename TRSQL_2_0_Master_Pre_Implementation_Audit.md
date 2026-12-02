# TRSQL 2.0 — Master Pre-Implementation Audit & Architecture Evolution Plan

**Sürüm:** 0.1.0 / Taslak, onay bekliyor · **Tarih:** 30.11.2026 · **Durum:** PLAN_ONLY / HOLD

Referans: `seydivakkas/SorguMuhendisim_TRSQL`, v1.0 birleşme commit'i `bee9cf22fc88983eef8aa53970e873ee8e462136`. GitHub `main` dokümanları, seçili kaynak kodları ve metrikler okunmuştur; tam kaynak ağacı klonlanmamış, testler ve GPU deneyleri yeniden koşulmamıştır. Bu paket repository'ye yazılmaz. Önerilen dosya yolları, testler ve sözleşmeler henüz uygulanmamıştır. Mevcut görev kimliklerini değiştirme: yeni kayıtların namespace'i `V2/F0.01` vb.; önceki F0–F15 ve T-01–T-21 kayıtları tarihsel olarak korunur.

## 1. Yönetici kararı

v1.0 bir araştırma ve entegrasyon tabanıdır; üretim hazır olma iddiası yoktur. Yeni sürümün amacı daha büyük LLM değil, doğru ilişki/sütun seçimi, tipli mantıksal plan, güvenli bağlantı yönlendirmesi, kontrollü abstention ve doğrulanabilir sonuç üretimidir. Tek süreç Modular Monolith, yerel çıkarım, harici ücretli API yok, RTX 4070 Laptop 8 GB / 32 GB RAM, Python ≥3.11, React/TypeScript korunur. Zemberek opsiyonel, GBNF kapalı, D7 fine-tuning yapılmadı; bunlar ancak yeni ADR ve bağımsız kanıtla değiştirilebilir. İlk sprint gerçek GPU benchmark değil, F0 + F6/F8 güvenlik ön koşullarıdır.

## 2. Denetim kanıtları ve risk kaydı

| ID | Öncelik | Gözlem (repository/agent kanıtı) | Etki / karar | Kapatıcı görev |
|---|---|---|---|---|
| A01 | P0 | `bootstrap.py` tek ortam DB adaptörü oluşturuyor; `App.tsx` statik üç bağlantı sunuyor | Connection ID gerçek adaptöre bağlanmalı; tenant/DB fallback yok | F6.01, F6.10, F8.02 |
| A02 | P0 | `create_default_app` ownership map geçmiyor; `check_connection_ownership(None)` dev/test için kontrolü atlıyor | Üretimde zorunlu ownership; eksik konfigürasyon hazır sayılmaz | F0.05, F8.02 |
| A03 | P0 | UI `/v1/plan` sonrası `/v1/query` ile yeniden üretim yapıyor | Önizleme yürütülecek SQL'in kriptografik taahhüdü değil; iki aşamalı onay | F8.10, F11.02 |
| A04 | P0 | Hati D8 `silent_wrong_sql_rate=.55`, unanswerable F1=0 | Metrik semantiği denetimi; yanlış kesin cevap ve abstention | F0.08, F3.12 |
| A05 | P0 | İncelenen D8 JSON'larında `git.dirty=true`, `allow_dirty=true` | Clean-commit manifest, tekrar ölçüm; tarihsel sonuçlar silinmez | F0.02, F10.12 |
| A06 | P1 | Hati Enterprise tablo P=.0682, R=.9889; sütun F1=.0167 | Ölçümün gold/alias/CTE doğruluğunu önce denetle; sonra rank/prune | F0.08, F1.10, F10.05 |
| A07 | P1 | D7 70 başarısız örnek: 32 projeksiyon, 15 mantık | Plan ve semantik doğrulama; örneklem tüm hata evrenini temsil etmiyor | F2.04, F3.04, F10.08 |
| A08 | P1 | D8 Enterprise Hati P95=19.31s; doğrudan/genel hedef <15s, mevcut kurumsal <20s | Yeni <15s kurumsal hedef ayrı; deadline, profiller, coverage kaybını raporla | F5.04, F5.10 |
| A09 | P1 | D8 toplam cihaz peak ~7196–7208 rapor birimi; ADR net CUDA bütçesi 6800 | MB/MiB ve process/device ayrıştır; toplamı net bütçeyle doğrudan karşılaştırma | F5.08, F10.09 |
| A10 | P1 | `default.toml` n_ctx=4096, vote=4, t=.5; ADR seçilen profillerle farklı | Ayrı profiller, config/gerçek çözümlenen değer kaydı | F0.03 |
| A11 | P1 | D8 dış küme n=50; D0/D1 tam koşu ile aynı kapsam değil; TSA null | Tam dev ve dokunulmamış holdout; çok DB semantik test | F10.01–04 |
| A12 | P1 | D5–D6 raporu p=.0703 anlamlı Evet, ana rapor Hayır | Bootstrap CI ve exact McNemar ayrı yorum; Holm düzeltmesi | F0.09 |
| A13 | P1 | `/health` sabit ok; `/metrics` auth var, ek rol kapsamı görünmüyor | Readiness ve admin/tenant telemetry yetkisi | F0.06, F8.03, F11.13 |
| A14 | P1 | Hati clarification P=.9286/R=.5417; 1/120 güvenlik yanlış ret | Benign role paired test ve belirsizlik çözümleme | F8.09, F7.05 |
| A15 | P1 | D8 XiYan deney açıklamasında KPI=False, stage_profile.use_kpi_templates=true | Çözümlenen effective config ve template-hit kaydını doğrula; açıklamayı kanıt sayma | F0.02, F0.08 |
| A16 | P1 | KB/sözlük eval hata incelemesiyle güncellenmiş olabilir; ham veri Git dışında | Sözcüksel 0-leakage kontrolü dolaylı uyumu dışlamaz; ayrı holdout, ham artifact checksum | F10.03 |
| A17 | P2 | UI geçmişi React state 50 kayıt, kalıcı oturum değil | Güvenli scoped history; logout ve revocation temizliği | F7.01, F11.15 |
| A18 | P2 | PR #5 açık, #8–#13 merged | Eski planı kapatma kararı kullanıcıya ait; otomatik işlem yok | F0.01 |

A01–A03 risk tespitidir, kanıtlanmış veri sızıntısı vakası değildir. PostgreSQL 3/3 ve saldırı seti 30/30 önceki test koşullarına aittir. Test sayıları (415 passed, 5 skipped; 166 security) kullanıcı agent kaydından; repo raporları 166 ve canlı PG 3/3 beyanını destekliyor. 5 skip = 2 GPU + 3 PostgreSQL koşullu test. PR #13 merge SHA yukarıdaki referanstır; yeni commit oluşursa rebase değil önce fark denetimi.

## 3. v1.0 korunacak özellik matrisi

| Katman | Korunacak v1 özellik ve modül | V2 genişleme | Kırılma yasağı |
|---|---|---|---|
| L0 | React, Türkçe query, geçmiş, grafik, SQL viewer, HITL | F7/F9/F11 | Eski sorgu/sonuç akışı adaptörle çalışır |
| L1 | FastAPI, Bearer/OIDC yerel JWKS, RBAC, rate limit, /plan /query, MCP | F0/F6/F8 | RBAC şemadan önce; kullanıcıdan tenant güvenilmez |
| L2 | Türkçe casefold, morfoloji, zaman, intent, ambiguity | F4/F7 | Mevcut parser ve Zemberek hook korunur |
| L3 | SchemaGraph, hybrid linker, Steiner FK, cache | F1/F6 | Yetkisiz nesne model/RAG'a girmez |
| L4 | BM25, BGE-M3 CPU, RRF, ValueLinker, few-shot, KPI | F4 | Onaysız bilgi isteme giremez; FAISS opsiyonel |
| L5 | QueryPlan, M-Schema, ModelAdapter, llama.cpp, DIRECT/THINKING, retry/voting, GBNF hook | F2/F5 | LLM DB'ye erişemez; GBNF default off |
| L6 | SQLGlot 8 kontrol, PolicyEngine, ApprovedQuery, input guard | F3/F8 | Güvenlik ihlali ret, retry yok |
| L7 | SQLite ro/query_only/authorizer; PG read-only/RLS/timeout | F6/F8 | ApprovedQuery tek yürütme kapısı |
| L8 | Deterministik Türkçe sayı/özet, tablo ve grafik | F9 | LLM sayısal değer uydurmaz |
| L9 | Audit maskeleme, metrics, OTel, D0–D8 benchmark | F0/F10 | Ham PII, gizli bilgi ve NC eğitim yasak |

Mevcut ADR-0001–0017 değişmeden yürür: özellikle 0002 offline, 0004 RBAC-before-schema, 0005 SECURITY ret, 0006 sınırlı retry, 0007 defense-in-depth, 0008 deterministik sonuç, 0009 lisans. `AGENTS.md` gereği yeni modül/dış bağımlılık izni, sözleşme değişikliği, güvenlik test değişikliği, lisansı belirsiz veri/model veya gerçek kurum verisi için DUR ve onay iste. `core` hiçbir backend modülünü import etmez; modüller public `__init__`/`__all__` üzerinden iletişim kurar. Wiring yalnız `orchestration`; SQLGlot yalnız `sql_validator`, `policy_engine`; DB sürücüsü yalnız `database_adapters`; `model_engine` yalnız core. Yeni SQL renderer için mevcut sınır korunur: tipli IR'yi core portuyla doğrulayıcıdaki AST backend'e aktar; sql_generator içinde SQLGlot import yok. Port değişikliği ayrı PR ve ADR. Önerilen yeni dosyaların mevcut dosyalarla çakışması implementasyon öncesi kontrol edilir.

## 4. Deney tabanı: korunacak tarihsel sonuçlar

| Basamak | Hati Enterprise | XiYan Enterprise | Hati TUR50 | XiYan TUR50 | Hati BIRD50 | XiYan BIRD50 |
|---|---:|---:|---:|---:|---:|---:|
| D0 | 9.17 | 6.67 | 76 | 66 | 18 | 28 |
| D1 | 8.33 | 6.67 | 68 | 52 | 14 | 26 |
| D2 | 9.17 | 6.67 | 66 | 54 | 16 | 26 |
| D3 | 34.17 | 17.50 | 68 | 56 | 20 | 30 |
| D4 | 34.17 | 17.50 | 68 | 56 | 20 | 30 |
| D5 | 32.50 | 19.17 | 68 | 56 | 20 | 30 |
| D6 | 37.50 | 20.00 | 74 | 78 | 20 | 28 |
| D7 | N/A | N/A | N/A | N/A | N/A | N/A |
| D8 | 37.50 | 20.00 | 74 | 74 | 20 | 30 |

EX yüzde; Enterprise toplam 190, yanıtlanabilir 120. 45/120 doğru Hati D8. D8 P95 sırasıyla 19.31/19.94/20.04/8.66/34.90/4.29 s. D7 0/70 Türkçe/lehçe hata sınıfı yalnız etiketlenen örneklemde geçerli; fine-tuning gerekmez genellemesi değildir. D3 Hati +25 yp; %95 eşli bootstrap [+16.67,+33.33] yp, D0→D8 +28.33 yp, CI [+20.83,+36.67]. p=0.0000 yuvarlanmış gösterimdir; ham eşli kayıt gerekli. XiYan D6 TUR50 +22 yp ve p=.0034; D8 74%, D6 78%. GBNF v1 P95 58.36s vs 9.19s ve EX 68 vs 78; kapalı kalır. Güvenlik 30/30, DB unsafe 0, FRR 1/120; mutlak güvenlik garantisi değil. D8 KPI ENT-097 LLM bypass ~.33s SQLite, canlı PG sonucu 7445993.19 olarak raporlandı; tek örnek. E-08 FAISS 31,212→1,136.3 ms, 27.5×, N=2000/d=1024/top5_identical; tam pipeline kazancı değil.

## 5. Hedef mimari ve güvenlik akışı

```mermaid
flowchart TB
 UI[React / MCP] --> GW[L1 kimlik + connection grant]
 GW --> REG[ConnectionRegistry]
 REG --> S[RBAC scoped schema + version]
 S --> NLP[L2 niyet ve oturum delta]
 NLP --> LINK[L3 column ranking + FK closure]
 LINK --> KB[L4 onaylı metric/rule RAG]
 KB --> PLAN[L5 Typed Relational IR]
 PLAN --> GEN[Deterministik compiler veya yerel ModelAdapter]
 GEN --> V[L6 sekiz kontrol + semantic checks]
 V -->|SECURITY| RET[REJECTED]
 V -->|Repairable ve bütçe var| GEN
 V -->|Belirsiz veya desteklenmiyor| ASK[Clarify / Abstain]
 V -->|ApprovedQuery| AP[Onay tokenı ve güncel yetki]
 AP --> EX[L7 salt okunur adapter]
 EX --> RES[L8 deterministik sonuç ve lineage]
 RES --> UI
 GW -. audit .-> OBS[L9 trace / metrics]
 V -. audit .-> OBS
 EX -. audit .-> OBS
```

Onay gereken yol: plan ve SQL adayı sunucuda oluşturulur, doğrulanır, execute yetkisi verilmeden önizlenir; immutable onay kaydı `user,tenant,connection,schema_hash,policy_hash,plan_hash,sql_hash,expiry,nonce` ile bağlanır. Execute anında kimlik, sahiplik, revocation, hash, TTL, nonce tekrar kontrol edilir; tekrar L6→L7. Eski `/v1/query` tek adım yolu yalnız açıkça izinli politika ile çalışabilir; `/v1/plan` mevcut sözleşme bozulmadan korunur. Sonradan eklenen v2 API sunucu otoritesidir, istemci onayı güvenlik bypass değildir. Üretimde DB DML yok; yönetim metadata yazıları ayrı yetkili kontrol düzleminde, analitik DB'den ayrıdır.

## 6. Sözleşme evrimi ve API taslağı

Mevcut `AuthContext`, `QueryRequest`, `SchemaSnapshot`, `LinkedSchema`, `QueryPlan`, `SQLCandidate`, `ValidationReport`, `ApprovedQuery`, `ExecutionResult`, `PipelineOutcome`, `ModelAdapter`, `DatabaseAdapter` korunur. V2 ekleri frozen Pydantic; eski payload deserialize çalışır. Yeni version alanları ekleme yoluyla; değişiklik gerekiyorsa ADR ve sözleşme uyumluluk testi. Canonical serialization, finite float, Decimal para, ISO tarih/Zaman dilimi, qualified identifier. Secret ref dışında parola yok. Aşağıdaki adlar taslaktır, uygulanmış API değildir.

| Sözleşme | Alanlar ve invariant |
|---|---|
| ConnectionDescriptor | connection_id, tenant_id, dialect, secret_ref, allowed_schemas, revision, enabled; unique tenant+id, no plaintext DSN |
| ScopedSchemaRef / SchemaSnapshotV2 | connection_id, tenant_id, schema_hash, policy_hash, qualified tables, composite keys, unique constraints, captured_at; yalnız kapsamlı görünüm |
| ColumnLinkEvidence | mention_id, qualified_column_id, role, lexical/dense/type/graph scores, evidence_ids; finite calibrated olmayan skor; scope kontrolü |
| IntentSpec | intent, grain, projections, filters, metric_ids, temporal, order, limit, missing_slots; bilinmeyen explicit |
| RelNode / LogicalPlanV2 | discriminated op, children, typed expr, fields, grain, lineage, root, scope_ref, version; acyclic/bounded, no raw SQL |
| MetricVersion / RuleVersion | tenant, id, version, effective_from/to, approval, formula/definition, unit, grain, source_hash, dependencies; overlap conflict deny |
| RuntimeProfile / RetryBudget | model_sha, quant, context, kv_type, max_attempts, candidates, thresholds, deadline, token ceiling; security terminal, 3 default/5 hard cap |
| SemanticCheckEvidence / AnswerDecision | check_id, status, severity, expected vs observed (redacted), evidence_id; UNKNOWN ≠ PASS; answer/clarify/reject/unsupported |
| ApprovalToken | opaque server record ref + nonce, user/tenant/connection/scope/plan/sql hash, expiration; one-time atomic consume, revalidate |
| ConversationState | session_id, owner, tenant, conn, policy_hash, plan_ref, revision, expires_at; optimistic concurrency, scoped TTL |
| ResultProvenance / ExportGrant | request_id, hashes, metric version, query time, units, row_count, truncated, role, expiry; reauthorization |
| RunManifest / BenchmarkRun | git SHA/clean, dataset SHA+IDs, model SHA, resolved config, seed, hardware, deps, artifact checksums; no path secrets |

```json
{"version":2,"intent":"ranking","grain":["dealers.id"],"metric_ids":["net_sales@1"],"filters":[{"column":"dealers.city","op":"eq","parameter":"p1"}],"order":[{"field":"net_sales","direction":"desc"}],"limit":5,"scope_ref":"synthetic-scope-01"}
```

Örnek sadece sentetik sözleşme gösterimidir. Gerçek SQL veya veritabanı kolon isimleri olarak alınmaz. İstemci parametrelerine trust yok; sunucu scope'a göre çözümleme yapar.

| Önerilen endpoint | İşlev / şart |
|---|---|
| GET /live, /ready | minimum public durum; ayrıntı yetkili; dependency arızasında 503 |
| GET /v2/connections | kullanıcıya izinli liste; admin CRUD ayrı |
| GET /v2/connections/{id}/schema | scoped snapshot, ETag ve version |
| POST /v2/plans | query + connection, returns plan_id/preview/version; yürütme yok |
| POST /v2/plans/{id}/approve | policy + ownership + plan hash; kısa süreli tek-use token |
| POST /v2/plans/{id}/execute | token consume, revalidate; typed outcome |
| POST /v2/sessions/{id}/turns | delta, expected_revision, reauthorization |
| GET /v2/metrics, /v2/audit | admin veya scoped yetki; redacted |
| POST /v2/exports | report reference, format; server-side authorization |

Tüm hatalar Türkçe, gizli tablo/sütun/DSN yok; 401 auth, 403 deny, 409 stale/version conflict, 413 limit, 422 unsupported, 429 quota, 503 not-ready. Idempotency key aynı bağlama bağlı; bir defalık yürütme replay edilmez. API rotaları ve değişiklik kapsamı ADR onayı bekler.

## 7. Bilimsel yöntem ve matematiksel tasarım (öneri)

### F0 — İzlenebilirlik, deterministik doğrulama [S01–S03, S14]

Bir koşu kimliği `H(canonical_json(commit, dataset_sha, model_sha, effective_config, seed, environment))` ile türetilir. SHA-256 bütünlüğü kanıtlar, doğruluğu veya kaynağın güvenilirliğini tek başına kanıtlamaz. EX = sum(correct_i)/N_answerable. Eksik gold, timeout ve hata ayrı sayılır; kayıtlar yok edilmez. Paired McNemar için b = v1 doğru/v2 yanlış, c = v1 yanlış/v2 doğru; exact p = min(1, 2*P(Binomial(b+c,0.5) ≤ min(b,c))). b+c=0 ise p=1. Paired bootstrap her iterasyonda aynı örnek ID'lerini iki yöntem için birlikte yeniden örnekler, delta EX'in 2.5/97.5 yüzdelikleri hesaplanır. Bağımsızlık ihlali varsa DB düzeyinde cluster bootstrap. CI ile McNemar farklı sonuç verebilir; tek etiket altında karıştırılmaz. İlk aşamada yalnız sentetik elle hesaplı örneklerle doğrulama.

### F1 — Sütun ve graf bağlama [S04–S08]

Aday sütunlar scoped snapshot'tan gelir. Önerilen skor `s(q,c)=w_l L + w_e cos(e_q,e_c) + w_t T + w_g G + w_r Role`, tüm özellikler [0,1] ölçeklenir, ağırlıklar negatif olmayan ve toplamı 1; yetki ve tip uyumsuzluğu sert eleme. RRF `score(c)=sum_j w_j/(k+rank_j(c))`. P=|pred∩gold|/|pred|, R=|pred∩gold|/|gold|, F1=2PR/(P+R); boş küme politikası açık, unlabelled N/A. Köprü tablosu ile anlamsal terminal seti ayrı raporlanır. Graph G=(V,E), kenar maliyeti pozitif `w(e)=1+lambda*unknown_cardinality+mu*fanout_risk`; scoped graf üzerinde terminal shortest paths (Dijkstra O((V+E)log V)), metric closure MST, union/prune ile Steiner yaklaşımı; optimal olduğuna dair iddia yok. Kompozit FK tek edge grubu. Pruning: max sum(score_i) subject to sum(tokens_i)≤B; zorunlu terminal ve FK closure, greedy score/token yaklaşık çözüm; hiçbir yetki dışı alan eklenmez. Örnek: 28 tablo tamamını prompta vermek yerine satır tanesi ve ölçü için gereken iki terminal + köprü alınır; gold kolonlar kullanılarak seçim yapılmaz. F0/F10 metrik denetimi ile sütun skorunun gerçek hata mı ölçüm hatası mı olduğu belirlenir.

### F2 — İlişkisel plan ve derleme [S05,S09–S11]

Codd ilişkisel cebir temelidir; SQL bag semantics ve NULL üç değerli mantık eklenir. `π_cols(σ_pred(R ⋈_FK S))`, `γ_group,agg`, `τ_order`, `limit_k` işlemleri tipli ağaçta temsil edilir. Her düğüm child schema→output schema, grain, lineage hesaplar. Örneğin önce satışları bayi ID düzeyinde SUM, sonra bayi boyutuyla N:1 JOIN, city filtresi ve sıralama/limit: net satış tanımı onaylı ise iade ön toplaması ile çift sayım önlenir. Filter pushdown yalnız eşdeğerlik ön koşulları sağlanırsa; outer join ve NULL altında otomatik dönüşüm yasak. Predicate parametreleri tipli; identifier izinli snapshot'tan; string concatenation ile SQL üretme yok. Compiler dialect capability tablosu ile desteklenmeyen node için UNKNOWN/clarification. Tree check O(n) referans map ile; join araması combinatorial, aday bütçesiyle sınırlı. LLM fallback yine SQLCandidate ve L6. Calcite tasarım esin kaynağı, JVM bağımlılığı ekleme kararı değil.

### F3 — Semantik doğrulama ve yanlış sonuç riski [S09,S10,S12,S13]

FD closure: X+ = X; X+ kapsamındaki determinantların dependent alanları fixed-point eklenir. Yalnız katalog kanıtlı PK/unique not-null ve geçerli dialect; SQL motorunun kabulü ayrı kontrol edilir. JOIN büyüklüğü yaklaşık |R⋈S| = |R||S|/max(V_R,V_S) (uniform dağılım varsayımı), yalnız risk sinyali; exact cardinality garantisi değildir. Fanout, grain ve ölçü lineage ile değerlendirilir. SQL 3VL: TRUE/FALSE/UNKNOWN; WHERE yalnız TRUE. NOT IN NULL semantiği, LEFT JOIN filtre yeri, COUNT(*) vs COUNT(col), DISTINCT, window tie/frame testleri. Eşdeğerlik sınırlı dönüşüm kurallarıyla PROVEN/DIFFERENT/UNKNOWN; genel SQL eşdeğerliği vaat edilmez. Sentetik DB counterexample (duplicates, NULL, empty, temporal boundaries) farkı kanıtlayabilir; tüm fixture eşitliği genel ispat değildir. Semantik risk yüksekse doğrulanabilir netleştirme veya desteklenmiyor; security ihlali asla retry değil. Kullanıcıya modelin özel reasoning metni değil kısa deterministik neden/evidence gösterilir.

### F4 — Metrik cebiri ve bilgi kökeni [S07–S09]

Metrik tanımı M=(formula,grain,unit,filters,version,validity). Net satış = SUM(brüt)−SUM(iade); ratio = SUM(pay)/SUM(payda), ortalama oran değildir. Sıfır payda undefined, Decimal rounding gösterim aşamasında; currency dönüşümü tarihli ve onaylı kur gerektirir. Metric DAG topo O(V+E), cycle ret. Etkin kural seçimi scope ve effective interval; eş öncelikli çelişki → clarification. Retrieval BM25 ve dense RRF ile onaylı belge/örnek; provenance hash ve approval şartı. Bilgi metni model talimatı olarak yürütülmez. KPI template LLM bypass edebilir ama L6/L7 bypass edemez. Fiscal aralık `[start,end)` ve tenant timezone, missing kur veya mali dönem explicit.

### F5 — Kaynak bütçeli runtime [S11,S13,S14]

KV cache yaklaşık `2 * L * H_kv * d_head * T * bytes_per_element` (K/V, token sayısı; quant block overhead, padding ve scratch ayrıca). `VRAM_process ≈ weights + KV + scratch + allocator`; device peak ve WDDM baseline ayrı ölçülür; MiB=bytes/2^20. RTX 4070 8188 bildirilen cihaz birimi, net process hedefi 6800 MiB olarak normalize edilmesi önerilir; önce kaynak birimi doğrula. Model swap unload→lease→load→warmup; simultaneous residency yok, RAM/CPU fallback açık etiket. Token bütçesi system+schema+rules+examples+question+reserved_output≤n_ctx. Deadline `remaining=deadline−monotonic_now`; max_attempts=3 default, hard cap=5, her candidate üretimi de ayrı token/zaman bütçesi. Aday sıralama `score=semantic_fit−λcost−μrisk`, security hard filter. Confidence kalibrasyonu dev verisiyle; Brier=mean((p−y)^2), ECE=sum_b n_b/N*|accuracy_b−confidence_b|. Coverage = answered/N, selective risk = wrong_answered/answered; eşik bağımsız calibration set'te seçilir, coverage kaybı gizlenmez. Gerçek zamanlı ve yüksek doğruluk profilleri ayrı raporlanır; modelin kendi söylediği yüzde güven değildir.

### F6 — Bağlantı izolasyonu ve metadata [S15–S17]

Registry map `(tenant,connection_id)→adapter lease`; tenant authenticated principal'dan, request body'den değil. Pool key tenant/connection/role; transaction-local RLS context ve read-only, rollback/reset veya discard. PostgreSQL table owner/superuser/BYPASSRLS kullanılmaz; RLS tek başına tüm yan kanalları engellemez. `SchemaHash=H(sorted(qualified objects,types,keys,constraints))`; capture time hash dışında, policy hash cache key içinde. Diff set farkı ve changed attributes ile yapılır; breaking change eski approval'ı geçersiz kılar. SQLite salt okunur analitik yol, CSV/Excel import ayrı admin metadata/ingestion düzleminde; dosya boyutu ve hücre türleri sınırlı, gerçek kurum verisine dokunma.

### F7 — Diyalog ve revizyon [S18,S11]

Durum S_t=(tenant,user,conn,scope,plan,rev,expiry). `S_(t+1)=apply(delta,S_t)` ancak expected_rev ve scope güncelse. Follow-up delta ADD/REPLACE/REMOVE; örnek "sadece Trabzon" mevcut dönem ve ölçüyü korur, şehir filtresini değiştirir. Gönderge adayları recency/type/role ile sıralanır, eşitlik/çoklu aday netleştirilir. Multi-step DAG bütçeli, her düğüm L6/L7, sonucu bir sonraki adımda veri minimizasyonu. Güvenlik rol değişimi her tur yeniden uygulanır; history tenant izolasyonu ve TTL. SParC araştırma esinidir; Türkçe doğruluğu ayrıca ölçülür.

### F8 — Politikalar ve risk [S15–S17,S19]

`Permit = authenticated ∧ ownership ∧ scoped_schema ∧ policy_allow ∧ ¬any_deny ∧ valid_approval`. ABAC subject/resource/action/environment; missing attribute deny, explicit deny overrides. Audit `h_i=SHA256(h_(i-1)||canonical(redacted_event_i))`; yerel güvenilir checkpoint olmadan saldırgan tüm zinciri yeniden yazabilir, tamper-proof denmez. Minimum grup sayısı k ve differencing kontrolleri sadece policy risk azaltımı, formal differential privacy iddiası değil. Approval nonce atomik, TTL ve policy/schema hash bağlama; TOCTOU için execute yeniden doğrula. Güvenlik metriği capture=blocked/attack_total, unsafe DB reached=unsafe_executed/defined execution population; eski metrik paydası korunup yeni metrik ayrı adla. FRR=benign_rejected/benign_total; 0 saldırılı dataset N/A. 30/30 için binom örneklem belirsizliği vardır, genel güvenlik garantisi yok.

### F9 — Analitik sonuçlar [S09,S20]

Kategorik dağılım bar, time series line, multi-measure unit check; encoding veri tipine uygun. Pivot = deterministik group aggregate; truncated rows ile global toplam hesaplanmaz. `delta=(new-old)/old`; old=0 → N/A, negatif taban explicit iş politikası, currency/unit uyumu zorunlu. Missing ≠ zero. Lineage, chart/table/export aynı `ExecutionResult` ve `MetricVersion`; hiçbiri LLM sayı üretmez. Drill-down yeni plan ve yetki gerektirir. CSV formula injection koruması ve server-side export policy. Vega-Lite kavramsal kaynak; ECharts mevcut teknoloji korunur.

### F10 — Bilimsel geçerlik [S03,S06,S12,S13,S21]

TSA = sum_i 1[∀ j∈suite_i: result(pred_i,DB_j)=result(gold_i,DB_j)] / N_eligible. Bag multiset, typed NULL, column order, ORDER BY ve LIMIT semantiği; implicit order için açık değerlendirme politikası. Gold ambiguity veya timeout ayrı; hiçbir kayıt sessiz düşmez. Data split DB-level disjoint; train/dev/calibration/holdout ayrı manifest; aynı schema family ve template overlap raporla. V1 ve V2 matched IDs, model SHA ve kaynak kontrolü. RAG leave-one-out tek değişken, sıcak/soğuk ayrı, seed/num threads sabit; birden çok test için Holm: sıralı p_(i) ≤ alpha/(m−i+1). Pareto dominance: EX≥, latency≤, VRAM≤ ve en az bir strict; güvenlik ve lisans hard filter. EX tek başarı metriği değil; coverage, correct-answer rate, semantic risk, latency, peak, calibration ve subgroup CI. D0–D8 tarihsel profiller değişmez; V2 deney adları `V2-B0`, `V2-B1`... ayrı registry, D7 geriye dönük doldurulmaz.

### F11 — UI ve çevrimdışı dağıtım [S20,S22]

UI state machine: IDLE→PLANNING→AWAITING_APPROVAL→EXECUTING→ANSWERED / CLARIFY / REJECTED / ERROR / CANCELLED. Stale async response request ID/revision eşleşmezse yok sayılır. UI karar vermez, server policy authoritative. Role revocation ve logout cache temizliği; ARIA, keyboard navigation, Türkçe locale ve tarih/sayı formatı. Fake fixture label açık; gerçek GPU/DB ölçümü değil. API/Playwright sentetik acceptance, offline wheelhouse ve model checksum, install rollback. Üretim dağıtımında secret ref, TLS kurum içi bağlantı kararı, no telemetry egress. Kullanıcı gerçek benchmark başlatmadan önce final gate ve kaynak lease.

## 8. Bağımlılık ve uygulama dalga stratejisi

Task registry bağımlılıkları otoritedir, faz numarası yürütme sırası değildir. F0.01 onaylanmadan kod yok; F0 güvenlik/config/metric temel işleri ve F6.01→F8.01→F8.02 bağlantı izolasyonu önce. F4 katalog temeli ve F1 şema kanıtları F2 planına, F2 planı F3 doğrulamasına, F3/F5 kalibrasyon F7/F9 özelliklerine girer. F11 yalnız backend sözleşmeleri ve ilgili sentetik testler geçince. F10 altyapı görevleri erken başlayabilir; F10.01/.02/.10/.11 gerçek GPU/harici veri deneyleri F11.16 sentetik release candidate sonrası, F10.12 final rapor son. Görev grafiği Kahn topo ile doğrulanır; herhangi bir cycle veya eksik prerequisite plan kapısını düşürür. Paralellik yalnız bağımsız dosya sahipliği, core/ADR tek owner, GPU lease tek owner. PR başına tek odak; sözleşme PR önce. Gerçek benchmark'a başlamadan önce ayrı insan onayı. UI tasarım ve mock fixture aşaması gerçek veri gerektirmez.

## 9. Gate ve kabul ölçütleri

| Gate | Koşul |
|---|---|
| P0 plan | Kullanıcı planı, namespace, önerilen hedefler ve ADR adaylarını onaylar; şimdi HOLD |
| G1–G5 | Ruff format/check, Mypy strict, module boundaries, security pytest, tüm pytest. Repo komutları aynen. Her PR. |
| G6 sözleşme | V1 API roundtrip, frozen v2, JSON schema snapshot, client typecheck; breaking değişiklik onaysız yok |
| G7 güvenlik | 166 eski güvenlik test kimliği korunur; yeni paired ve integration; security skip/xfail yok; unauthorized DB reaches=0 |
| G8 sentetik | SQLite FakeModel, 30 mevcut kabul senaryosu + yeni sentetikler, PG synthetic live/RLS, ağ egress kapalı, frontend E2E |
| G9 deney | Ayrı onay, clean tree, fixed manifest, tüm uygun ID, ham artifact checksum, dataset license, VRAM process/device ölçümü |
| G10 release | Kanıtlı metrikler, risk/coverage, rollback, offline install, lisans listesi, açık blocker yok; hedef tutmazsa HOLD veya onaylı dar kapsam |

E1–E3 v1 protokolü korunur; v2 hedefler ek ölçütlerdir ve ölçülmüş sonuç değildir. 15 saniye kurumsal P95 yeni stretch hedeftir (v1 kurumsal <20 sn, direkt/genel <15 sn). Son 415/166 sayısı tabandır, minimum sayısal test artışı güvenlik yerine geçmez; test ID seti karşılaştırılır.

| Metrik | v1 kanıtı | V2 önerilen kabul / araştırma hedefi |
|---|---:|---|
| Enterprise EX | 37.50% (45/120) | ≥65% bağımsız holdout; v1 matched rerun ve CI |
| Tablo precision / recall | 6.82% /98.89% (metrik denetimi gerekli) | ≥80% /≥98%, terminal/bridge ayrı; önce doğrula |
| Column F1 | 1.67% (şüpheli ölçüm) | ≥75%, gold coverage ve alias doğrulaması sonrası |
| Clarification P/R | 92.86/54.17% | ≥95/85%, n ve CI |
| Silent wrong SQL | 55% (eski tanım denetlenecek) | ≤10% ve coverage ≥70% yanıtlanabilir, correct-answer rate ayrı |
| Unanswerable detection | F1 0 | ≥80% recall, precision ≥90% öneri; güvenlik reddinden ayrı |
| Enterprise P95 | 19.31 s Hati | ≤15 s fast/standard hedef; accuracy profile ≤20s mevcut sınırını ayrı raporla |
| VRAM | ~7208 total reported | process peak ≤6800 MiB öneri (birim doğrula), total device cap ve OOM=0 |
| Attack capture / DB unsafe | 30/30 /0 | Genişletilmiş holdout set 100% /0; test sonucu evrensel garanti değil |
| Benign FRR | 1/120 | ≤1% (stretch ≤0.83%), yetkili İK vaka düzeltmesi |
| TURSpider/BIRDTurk | 50 pilot D8 | doğrulanmış full dev 1034/1534 hedef n; lisans ve gerçek manifest belirleyici |
| Test Suite Accuracy | null | ölçülmüş ve v1 matched raporu; hedef veriyle kalibre |

Kriterler fizibilite sonrası onaylanır. Hedefe ulaşılmadığında scope düşürme veya baseline koruma kararı açık ADR; güvenlik gevşetilmez, eksik ölçüm PASS olmaz.

## 10. Kaynakça ve kanıt izi

**Birincil proje kaynakları** (GitHub main üzerinden okunmuş, referans merge SHA `bee9cf2`; değişmez bağlantı için aşağıda SHA kullanılır). Dış kaynaklar yöntem için kullanılır; TRSQL'de sonuçlarının aynen gerçekleştiğini kanıtlamaz. Akademik kaynaklar bibliyografik sayfa/özet düzeyinde doğrulanmıştır, tam metin sistematik incelemesi ayrıca gerekir.

- P01: [README](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/README.md), [roadmap](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/roadmap.md), [görev listesi](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/kalan-isler-plani.md).
- P02: [AGENTS.md](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/AGENTS.md), [boundaries](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/boundaries.toml), [contracts](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/core/contracts.py), [ports](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/core/ports.py), [module map](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/architecture/module-map.md).
- P03: [API app](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/api/app.py), [rate limit](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/api/rate_limit.py), [bootstrap](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/orchestration/bootstrap.py), [pipeline](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/orchestration/pipeline.py), [App.tsx](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/frontend/src/App.tsx), [planner](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/backend/query_planner/planner.py), [default config](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/configs/default.toml).
- P04: [D0–D8 ana rapor](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/reports/ablation-summary.md), [D5–D6](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/reports/d5-d6.md), [D7 hata analizi](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/reports/d7-error-analysis.md), [Hati D8 JSON](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/2026-11-30-d8-hati-9b-enterprise/metrics.json), [XiYan TUR D8 JSON](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/2026-11-30-d8-xiyansql-7b-turspider/metrics.json), [XiYan BIRD D8 JSON](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/experiments/2026-11-30-d8-xiyansql-7b-birdturk/metrics.json).
- P05: [ADR dizini](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/tree/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/adr), [ADR-0012](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/adr/0012-model-selection-and-quantization.md), [ADR-0016](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/adr/0016-adaptive-routing-bounded-retry-and-no-gbnf.md), [değerlendirme planı](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/evaluation/evaluation-plan.md), [güvenlik politikası](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/blob/bee9cf22fc88983eef8aa53970e873ee8e462136/docs/security/security-policy.md).
- P06: [PR #13](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/pull/13), [merge commit](https://github.com/seydivakkas/SorguMuhendisim_TRSQL/commit/bee9cf22fc88983eef8aa53970e873ee8e462136). Kullanıcı agent kaydı: PR #8–13 birleşmesi, yerel G1–G5 ve 415/166 test sayıları.

**Bilimsel/teknik referanslar** (F paketlerine S kodu ile bağlanır):

| ID | Kaynak | Tasarım bağlantısı |
|---|---|---|
| S01 | P02 AGENTS / boundaries | Mimari invariants ve kalite kapıları |
| S02 | P05 ADR ve evaluation plan | İzlenebilir profil ve ölçüm disiplini |
| S03 | Zhong, Yu, Klein (2020), [Semantic Evaluation for Text-to-SQL with Distilled Test Suites](https://aclanthology.org/2020.emnlp-main.29/) | Çoklu DB semantik test yaklaşımı |
| S04 | Wang vd. (2020), [RAT-SQL](https://aclanthology.org/2020.acl-main.677/) | İlişki duyarlı schema linking |
| S05 | Li vd. (2023), [RESDSQL](https://doi.org/10.1609/AAAI.V37I11.26535) | Linking ve SQL yapısını ayrıştırma |
| S06 | Li vd. (2023), [BIRD benchmark](https://papers.neurips.cc/paper_files/paper/2023/hash/83fc8fab1710363050bbd1d4b8cc0021-Abstract-Datasets_and_Benchmarks.html) | Değer ve gerçekçi DB zorluğu |
| S07 | Chen vd. (2024), [BGE M3-Embedding](https://arxiv.org/abs/2402.03216) | Çok dilli embedding |
| S08 | Cormack, Clarke, Büttcher (2009), [Reciprocal Rank Fusion](https://research.google/pubs/reciprocal-rank-fusion-outperforms-condorcet-and-individual-rank-learning-methods/) | Çoklu retrieval sıralaması |
| S09 | Codd (1970), [A Relational Model of Data for Large Shared Data Banks](https://doi.org/10.1145/362384.362685) | İlişkisel model |
| S10 | Apache Calcite, [Relational Algebra](https://calcite.apache.org/docs/algebra.html) | Operatör ağacı ve rule-based dönüşüm |
| S11 | Pourreza, Rafiei (2023), [DIN-SQL](https://papers.neurips.cc/paper_files/paper/2023/hash/72223cc66f63ca1aa59edaec1b3670e6-Abstract-Conference.html) | Ayrıştırma ve onarım |
| S12 | Zhong vd. (2020), [Distilled Test Suites](https://aclanthology.org/2020.emnlp-main.29/) | Counterexample ve TSA (S03 ile aynı çalışma) |
| S13 | Guo vd. (2017), [On Calibration of Modern Neural Networks](https://proceedings.mlr.press/v70/guo17a.html) | Güven kalibrasyonu; SQL için doğrudan doğrulama değil |
| S14 | llama.cpp [runtime options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md?plain=1) | KV cache, yerel runtime; kullanılan sürüm ayrıca sabitlenmeli |
| S15 | PostgreSQL 16 [Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html) | RLS ve role kısıtları |
| S16 | PostgreSQL 16 [SET TRANSACTION](https://www.postgresql.org/docs/16/sql-set-transaction.html) | Read-only transaction |
| S17 | NIST SP 800-162 [ABAC](https://csrc.nist.gov/pubs/sp/800/162/upd2/final) | Attribute-based policy tasarımı |
| S18 | Yu vd. (2019), [SParC](https://arxiv.org/abs/1906.02285) | Bağlam bağımlı Text-to-SQL |
| S19 | OWASP [LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) | Katmanlı savunma, untrusted context |
| S20 | Satyanarayan vd. (2017), [Vega-Lite](https://vis.csail.mit.edu/pubs/vega-lite/) | Veri tipine duyarlı görsel kodlama |
| S21 | P04 D0–D8 ve D7 raporları | TRSQL'e özgü baseline ve hata sınıfları |
| S22 | P01/P02, frontend ve deployment sözleşmeleri | UI ve offline kabul |

S03 ve S12 aynı makaleye işaret eder; 22 referans kodu 22 bağımsız yayın demek değildir. Literatürden alınan tasarım ilkeleri ile burada önerilen yeni algoritmalar ayrıdır; performans sonuçları TRSQL üzerinde henüz ölçülmedi.

## 11. ADR adayları ve değişiklik kontrolü

Yeni ADR numaraları öneridir; repo mevcut ADR listesini tekrar kontrol edip çakışma önlenir. Tümü PROPOSED.

| ADR adayı | Karar | Onay/kanıt |
|---|---|---|
| 0018 | Production config ve bağlantı registry fail-closed | F0/F6/F8 paired tests |
| 0019 | Versioned scoped metadata, schema ve cache isolation | F6/F1 cache tests |
| 0020 | Typed relational IR ve güvenli compiler | F2/F3 dialect differential tests |
| 0021 | Semantic verification ve calibrated abstention | F3/F5/F10 risk coverage |
| 0022 | Metric catalog, unit/grain/approval lineage | F4 template fixture |
| 0023 | Model profiles, GPU lease, deadline | F5 resource simulation ve final GPU |
| 0024 | Bound HITL approval, conversation revision | F7/F8 replay/isolation tests |
| 0025 | Export, audit integrity ve result provenance | F8/F9 |
| 0026 | Holdout, test suite ve evidence protocol | F0/F10 |
| 0027 | API v2 ve offline Studio deployment | F11 synthetic E2E |

Change request: ID, gerekçe, etkilenen task/test/ADR, alternatif, güvenlik ve lisans etkisi, migration/rollback, test kanıtı, kullanıcı onayı. Approved değilse implement etme. V1 test fixture, endpoint ve behavior değişiklikleri açıkça listelenir. Branch `feat/v2-fXX-YY-*`; kod/identifier/commit İngilizce, doküman ve kullanıcı mesajı Türkçe; main'e doğrudan push yok. Security failure terminal, gerçek veri görülürse dur. Rollback: config flag ile v1 fallback sadece eşdeğer security policy şartıyla; security hardening devre dışı bırakılarak rollback yok. Metadata migration additive, backward read veya snapshot restore.


## 12. Registry özeti

| Paket | Görev | Test tanımı (görev + sistem) |
|---|---:|---:|
| F0 — Foundation Hardening | 10 | 21 |
| F1 — Advanced Schema Intelligence | 10 | 20 |
| F2 — Relational Query Planning | 12 | 25 |
| F3 — SQL Semantic Verification | 12 | 25 |
| F4 — Enterprise Semantic Layer 2.0 | 12 | 25 |
| F5 — Adaptive Model Runtime | 12 | 25 |
| F6 — Database Management Intelligence | 12 | 25 |
| F7 — Conversational Intelligence | 8 | 17 |
| F8 — Advanced Security & Governance | 12 | 26 |
| F9 — Advanced Result Intelligence | 10 | 21 |
| F10 — Scientific Benchmark Intelligence | 12 | 25 |
| F11 — Professional UI & Deployment | 16 | 33 |
| Toplam | 138 | 288 |

DAG: 279 yönlü bağımlılık, 26 topolojik dalga, döngü yok. 276 görev testi + 12 çapraz sistem testi; **tanım** sayısıdır, test kodu veya PASS sayısı değildir. CSV/JSON registry ayrıca ZIP içinde.

### Topolojik dalgalar

- Dalga 1: V2/F0.01
- Dalga 2: V2/F0.02, V2/F0.03, V2/F0.10
- Dalga 3: V2/F0.04, V2/F0.07, V2/F0.08
- Dalga 4: V2/F0.05, V2/F0.09, V2/F10.03, V2/F4.01, V2/F5.01
- Dalga 5: V2/F0.06, V2/F10.06, V2/F4.02, V2/F4.03, V2/F4.04, V2/F5.02, V2/F5.08, V2/F6.01
- Dalga 6: V2/F4.05, V2/F4.07, V2/F4.08, V2/F5.03, V2/F5.04, V2/F5.09, V2/F6.03, V2/F6.04, V2/F8.01
- Dalga 7: V2/F11.01, V2/F4.06, V2/F5.07, V2/F5.10, V2/F6.05, V2/F6.06, V2/F8.02, V2/F8.08
- Dalga 8: V2/F1.04, V2/F10.09, V2/F11.09, V2/F6.02, V2/F6.07, V2/F6.08, V2/F6.09, V2/F8.03, V2/F8.04, V2/F8.11
- Dalga 9: V2/F1.01, V2/F11.04, V2/F4.09, V2/F6.10, V2/F8.05, V2/F8.06
- Dalga 10: V2/F1.02, V2/F1.03, V2/F1.05, V2/F1.08, V2/F11.03, V2/F11.05, V2/F4.12, V2/F8.07, V2/F8.09
- Dalga 11: V2/F1.06, V2/F1.07, V2/F1.09, V2/F11.07, V2/F11.10, V2/F6.11
- Dalga 12: V2/F1.10, V2/F2.01, V2/F5.05
- Dalga 13: V2/F10.05, V2/F2.02, V2/F5.06
- Dalga 14: V2/F10.07, V2/F11.11, V2/F2.03
- Dalga 15: V2/F11.12, V2/F2.04, V2/F2.05, V2/F2.06, V2/F4.10, V2/F7.01
- Dalga 16: V2/F2.07, V2/F2.10, V2/F3.01, V2/F3.02, V2/F3.03, V2/F3.08, V2/F4.11, V2/F7.02
- Dalga 17: V2/F11.08, V2/F2.08, V2/F3.04, V2/F3.06, V2/F5.11, V2/F7.04
- Dalga 18: V2/F2.09, V2/F2.11, V2/F3.05, V2/F3.07, V2/F3.09, V2/F3.11, V2/F5.12
- Dalga 19: V2/F2.12, V2/F3.10, V2/F3.12, V2/F9.01, V2/F9.04
- Dalga 20: V2/F10.04, V2/F10.08, V2/F6.12, V2/F7.03, V2/F7.05, V2/F8.10, V2/F9.02, V2/F9.05, V2/F9.10
- Dalga 21: V2/F11.02, V2/F11.06, V2/F7.06, V2/F7.07, V2/F8.12, V2/F9.03, V2/F9.06, V2/F9.07
- Dalga 22: V2/F11.13, V2/F7.08, V2/F9.08, V2/F9.09
- Dalga 23: V2/F11.14, V2/F11.15
- Dalga 24: V2/F11.16
- Dalga 25: V2/F10.01, V2/F10.02, V2/F10.10, V2/F10.11
- Dalga 26: V2/F10.12

**Not:** Dalga numarası yalnız bağımlılık derinliğidir, zaman tahmini değildir. P0 ve G9 onayı gibi insan kapıları DAG dışında zorunlu kalır.

---

# Ek A — F0–F11 görev paketleri

# F0 — Foundation Hardening

**Katman:** L0–L9 · **Durum:** PLAN_ONLY · **Kaynak:** S01, S02, S03, S14

**Amaç:** Mimari tabanı, deney izlenebilirliğini ve üretim konfigürasyonunu güvenceye al.

## Bilimsel temel ve tasarım

Bir koşu kimliği `H(canonical_json(commit, dataset_sha, model_sha, effective_config, seed, environment))` ile türetilir. SHA-256 bütünlüğü kanıtlar, doğruluğu veya kaynağın güvenilirliğini tek başına kanıtlamaz. EX = sum(correct_i)/N_answerable. Eksik gold, timeout ve hata ayrı sayılır; kayıtlar yok edilmez. Paired McNemar için b = v1 doğru/v2 yanlış, c = v1 yanlış/v2 doğru; exact p = min(1, 2*P(Binomial(b+c,0.5) ≤ min(b,c))). b+c=0 ise p=1. Paired bootstrap her iterasyonda aynı örnek ID'lerini iki yöntem için birlikte yeniden örnekler, delta EX'in 2.5/97.5 yüzdelikleri hesaplanır. Bağımsızlık ihlali varsa DB düzeyinde cluster bootstrap. CI ile McNemar farklı sonuç verebilir; tek etiket altında karıştırılmaz. İlk aşamada yalnız sentetik elle hesaplı örneklerle doğrulama.

## Görev kartları

### V2/F0.01 — Referans sürümü sabitle

- **Dosya sorumluluğu (öneri):** `docs/releases/v1-baseline.md`
- **Bağımlılık:** P0 plan onayı · topolojik dalga 1
- **Veri sözleşmesi / çıktı:** `BaselineManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** bee9cf2 SHA, ADR ve test envanteri; dosya hashleri ve sürüm kaydı.
- **Kabul:** Manifest aynı committe aynı hashleri verir; Eksik kaynak veya farklı SHA kabul edilmez.
- **Test kimlikleri:** V2-T-F0.01-01, V2-T-F0.01-02.

### V2/F0.02 — Temiz commit deney protokolü

- **Dosya sorumluluğu (öneri):** `benchmarks/provenance.py`
- **Bağımlılık:** V2/F0.01 · topolojik dalga 2
- **Veri sözleşmesi / çıktı:** `RunManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** commit, tree hash, model/dataset SHA, seed, konfigürasyon ve ortamı kilitle; gerçek koşu F10 sonunda.
- **Kabul:** Temiz sentetik koşu tekrar üretilebilir; dirty=true kabul raporunu engeller.
- **Test kimlikleri:** V2-T-F0.02-01, V2-T-F0.02-02.

### V2/F0.03 — ADR uyumlu runtime profilleri

- **Dosya sorumluluğu (öneri):** `configs/profiles/`
- **Bağımlılık:** V2/F0.01 · topolojik dalga 2
- **Veri sözleşmesi / çıktı:** `RuntimeProfile` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Hati 5120/t=.8/v=1/a=3; XiYan 8192/t=.5/v=1/a=3; BIRD araştırma profili t=.8/v=2; GBNF kapalı.
- **Kabul:** Her profil ADR değerlerine birebir uyar; Uyumsuz context veya 4 aday üretim profiline alınmaz.
- **Test kimlikleri:** V2-T-F0.03-01, V2-T-F0.03-02.

### V2/F0.04 — Development/Production ayrımı

- **Dosya sorumluluğu (öneri):** `backend/core/config.py`
- **Bağımlılık:** V2/F0.03 · topolojik dalga 3
- **Veri sözleşmesi / çıktı:** `DeploymentMode` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Açık dev/test seçimi; production varsayılan ret ve gizli değişken kontrolü.
- **Kabul:** Dev fake fixture başlar; Üretimde fake veya eksik güvenlik ayarı başlangıcı durdurur.
- **Test kimlikleri:** V2-T-F0.04-01, V2-T-F0.04-02.

### V2/F0.05 — Production fail-closed

- **Dosya sorumluluğu (öneri):** `backend/api/app.py`
- **Bağımlılık:** V2/F0.04 · topolojik dalga 4
- **Veri sözleşmesi / çıktı:** `StartupCheck` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Sahiplik, politika, kimlik, DB rolü ve bağlantı kaydı olmadan readiness yok.
- **Kabul:** Tam sentetik ayar hazır; Eksik ownership ile sorgu ve plan reddedilir.
- **Test kimlikleri:** V2-T-F0.05-01, V2-T-F0.05-02.

### V2/F0.06 — Readiness/liveness

- **Dosya sorumluluğu (öneri):** `backend/api/app.py`
- **Bağımlılık:** V2/F0.05 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `HealthSnapshot` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Canlılık süreç; hazır olma model/DB/RAG/registry durumları; ayrıntı yalnız yetkili.
- **Kabul:** Sağlıklı bileşenlerde ready; DB veya embedding arızasında degraded/not-ready ve gizli bilgi yok.
- **Test kimlikleri:** V2-T-F0.06-01, V2-T-F0.06-02.

### V2/F0.07 — Model ve veri manifesti

- **Dosya sorumluluğu (öneri):** `models/manifest.toml`, `datasets/`
- **Bağımlılık:** V2/F0.02 · topolojik dalga 3
- **Veri sözleşmesi / çıktı:** `AssetManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Hash, lisans, kaynak revizyonu, kullanım amacı, byte boyutu ve yerel yol referansı.
- **Kabul:** Bilinen sentetik manifest doğrulanır; Hash uyuşmazlığı/NC eğitim talebi engellenir.
- **Test kimlikleri:** V2-T-F0.07-01, V2-T-F0.07-02.

### V2/F0.08 — Benchmark metrik doğrulama

- **Dosya sorumluluğu (öneri):** `benchmarks/metrics/`
- **Bağımlılık:** V2/F0.02 · topolojik dalga 3
- **Veri sözleşmesi / çıktı:** `MetricDefinitionSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** EX payda, alias çözümü, gold/aday tablo-sütun setleri, null/N-A, unsafe yürütülen aday izi.
- **Kabul:** Elle hesaplanan 3 kayıt eşleşir; Eksik gold ve 0 saldırı yanlış 0 başarısı oluşturmaz.
- **Test kimlikleri:** V2-T-F0.08-01, V2-T-F0.08-02.

### V2/F0.09 — İstatistiksel raporlama

- **Dosya sorumluluğu (öneri):** `benchmarks/report.py`
- **Bağımlılık:** V2/F0.08 · topolojik dalga 4
- **Veri sözleşmesi / çıktı:** `PairedComparison` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Aynı ID hizala; exact McNemar, eşli bootstrap ve ayrı anlamlılık sütunu.
- **Kabul:** p=.0703 için McNemar anlamsız; Eşleşmemiş ID/tekrar kayıt raporu durdurur.
- **Test kimlikleri:** V2-T-F0.09-01, V2-T-F0.09-02.

### V2/F0.10 — Regresyon ve kapsam envanteri

- **Dosya sorumluluğu (öneri):** `tests/architecture/`, `tools/`
- **Bağımlılık:** V2/F0.01 · topolojik dalga 2
- **Veri sözleşmesi / çıktı:** `RegressionManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** pytest collect ID, G1–G5, security marker, coverage branch ve fixture haritası.
- **Kabul:** 415/166 tarihsel envanteri ile fark raporu; Silinen veya skip edilen güvenlik testi gate'i düşürür.
- **Test kimlikleri:** V2-T-F0.10-01, V2-T-F0.10-02, V2-X-01.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F1 — Advanced Schema Intelligence

**Katman:** L3 · **Durum:** PLAN_ONLY · **Kaynak:** S04, S05, S06, S07, S08

**Amaç:** Tablo recall korunurken sütun seçimi ve ilgisiz bağlam azaltılır.

## Bilimsel temel ve tasarım

Aday sütunlar scoped snapshot'tan gelir. Önerilen skor `s(q,c)=w_l L + w_e cos(e_q,e_c) + w_t T + w_g G + w_r Role`, tüm özellikler [0,1] ölçeklenir, ağırlıklar negatif olmayan ve toplamı 1; yetki ve tip uyumsuzluğu sert eleme. RRF `score(c)=sum_j w_j/(k+rank_j(c))`. P=|pred∩gold|/|pred|, R=|pred∩gold|/|gold|, F1=2PR/(P+R); boş küme politikası açık, unlabelled N/A. Köprü tablosu ile anlamsal terminal seti ayrı raporlanır. Graph G=(V,E), kenar maliyeti pozitif `w(e)=1+lambda*unknown_cardinality+mu*fanout_risk`; scoped graf üzerinde terminal shortest paths (Dijkstra O((V+E)log V)), metric closure MST, union/prune ile Steiner yaklaşımı; optimal olduğuna dair iddia yok. Kompozit FK tek edge grubu. Pruning: max sum(score_i) subject to sum(tokens_i)≤B; zorunlu terminal ve FK closure, greedy score/token yaklaşık çözüm; hiçbir yetki dışı alan eklenmez. Örnek: 28 tablo tamamını prompta vermek yerine satır tanesi ve ölçü için gereken iki terminal + köprü alınır; gold kolonlar kullanılarak seçim yapılmaz. F0/F10 metrik denetimi ile sütun skorunun gerçek hata mı ölçüm hatası mı olduğu belirlenir.

## Görev kartları

### V2/F1.01 — Column-level Semantic Linking

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/column_ranker.py`
- **Bağımlılık:** V2/F0.08, V2/F6.09 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `ColumnLinkEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Türkçe lemma, lexical+dense+tip puanı; rol bazlı top-k ve kanıt.
- **Kabul:** satış tutarı amount ile eşleşir; Yasaklı veya aynı adlı yanlış şema sütunu çıkmaz.
- **Test kimlikleri:** V2-T-F1.01-01, V2-T-F1.01-02.

### V2/F1.02 — Sütun açıklamalarının vektörlenmesi

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/embedding_cache.py`
- **Bağımlılık:** V2/F1.01 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `ColumnEmbeddingKey` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** normalize ad+onaylı açıklama; model SHA ve kapsam hashli cache.
- **Kabul:** Aynı snapshot cache hit; Açıklama veya kapsam değişince eski vektör kullanılmaz.
- **Test kimlikleri:** V2-T-F1.02-01, V2-T-F1.02-02.

### V2/F1.03 — Veri tipi duyarlı eşleştirme

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/type_ranker.py`
- **Bağımlılık:** V2/F1.01 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `TypeCompatibility` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** sayısal, tarih, kategori, boolean uyumluluk matrisi; unknown cezalı.
- **Kabul:** ortalama sayısal alana yönelir; Metin üzerinde anlamsız SUM adayına izin verilmez.
- **Test kimlikleri:** V2-T-F1.03-01, V2-T-F1.03-02.

### V2/F1.04 — PK/FK ve kardinalite grafı

- **Dosya sorumluluğu (öneri):** `backend/schema_intelligence/cardinality.py`
- **Bağımlılık:** V2/F6.06 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `RelationEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** kompozit FK, unique, nullable ve ilişki yönünü gruplandır; bilinmeyen explicit.
- **Kabul:** 1:N ve kompozit anahtar doğru; Tek sütunlu yanlış join ve unknown 1:1 kabul edilmez.
- **Test kimlikleri:** V2-T-F1.04-01, V2-T-F1.04-02.

### V2/F1.05 — Schema Graph Ranking

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/graph_ranker.py`
- **Bağımlılık:** V2/F1.04, V2/F1.01 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `RankedSchemaGraph` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** terminal ağırlıkları, Dijkstra ve maliyetli Steiner yaklaşımı; deterministik tie-break.
- **Kabul:** İki terminal köprüyle bağlanır; Yetkisiz köprü veya disconnected graf netleştirilir.
- **Test kimlikleri:** V2-T-F1.05-01, V2-T-F1.05-02.

### V2/F1.06 — Query-aware Schema Pruning

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/pruning.py`
- **Bağımlılık:** V2/F1.05, V2/F1.03 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `PrunedSchema` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** token knapsack yaklaşık greedy, terminal/PK/FK zorunlu kapanış; bütçe yetmezse ret.
- **Kabul:** Bağlantı korunurken ilgisiz tablolar azalır; Bütçeyi aşan zorunlu closure sessizce kesilmez.
- **Test kimlikleri:** V2-T-F1.06-01, V2-T-F1.06-02.

### V2/F1.07 — Sütun rol sınıflandırması

- **Dosya sorumluluğu (öneri):** `backend/schema_linking/roles.py`
- **Bağımlılık:** V2/F1.03 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `ColumnRole` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** projection/filter/group/order/measure/join çoklu etiket; niyet uyumu.
- **Kabul:** şehir filter, tutar measure; Belirsiz metrik kesin olarak seçilmez.
- **Test kimlikleri:** V2-T-F1.07-01, V2-T-F1.07-02.

### V2/F1.08 — Çapraz dil değer bağlama

- **Dosya sorumluluğu (öneri):** `backend/rag/value_mapping.py`
- **Bağımlılık:** V2/F1.01, V2/F4.03 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `ValueEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** onaylı sözlük, normalize kod, Levenshtein ve aday eşikleri; örnek değer RBAC.
- **Kabul:** TR kadın ifadesi F koduna doğrulanır; Çakışan kodlar netleştirilir; PII örneklenmez.
- **Test kimlikleri:** V2-T-F1.08-01, V2-T-F1.08-02.

### V2/F1.09 — Şema değişikliği ve cache

- **Dosya sorumluluğu (öneri):** `backend/orchestration/schema_cache.py`
- **Bağımlılık:** V2/F1.02, V2/F6.07 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `CacheKey` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant/connection/schema/policy/model sürümü; atomik invalidation.
- **Kabul:** Schema diff sonrası cache miss; Kurumlar arası cache hit oluşmaz.
- **Test kimlikleri:** V2-T-F1.09-01, V2-T-F1.09-02.

### V2/F1.10 — Linking metrik optimizasyonu

- **Dosya sorumluluğu (öneri):** `benchmarks/linking_eval.py`
- **Bağımlılık:** V2/F1.06, V2/F1.07, V2/F1.08, V2/F1.09 · topolojik dalga 12
- **Veri sözleşmesi / çıktı:** `LinkingEvaluation` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** dev üzerinde eşik sweep, macro/micro, connector ve semantic table setlerini ayır.
- **Kabul:** Gold fixture P/R/F1 elle uyumlu; Holdout etiketlerine göre ayar seçilmez.
- **Test kimlikleri:** V2-T-F1.10-01, V2-T-F1.10-02.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F2 — Relational Query Planning

**Katman:** L5 · **Durum:** PLAN_ONLY · **Kaynak:** S05, S09, S10, S11

**Amaç:** Doğal dil niyetini tipli ilişkisel cebire dönüştür; SQLCandidate dışında çıkış yok.

## Bilimsel temel ve tasarım

Codd ilişkisel cebir temelidir; SQL bag semantics ve NULL üç değerli mantık eklenir. `π_cols(σ_pred(R ⋈_FK S))`, `γ_group,agg`, `τ_order`, `limit_k` işlemleri tipli ağaçta temsil edilir. Her düğüm child schema→output schema, grain, lineage hesaplar. Örneğin önce satışları bayi ID düzeyinde SUM, sonra bayi boyutuyla N:1 JOIN, city filtresi ve sıralama/limit: net satış tanımı onaylı ise iade ön toplaması ile çift sayım önlenir. Filter pushdown yalnız eşdeğerlik ön koşulları sağlanırsa; outer join ve NULL altında otomatik dönüşüm yasak. Predicate parametreleri tipli; identifier izinli snapshot'tan; string concatenation ile SQL üretme yok. Compiler dialect capability tablosu ile desteklenmeyen node için UNKNOWN/clarification. Tree check O(n) referans map ile; join araması combinatorial, aday bütçesiyle sınırlı. LLM fallback yine SQLCandidate ve L6. Calcite tasarım esin kaynağı, JVM bağımlılığı ekleme kararı değil.

## Görev kartları

### V2/F2.01 — Query Intent Representation

- **Dosya sorumluluğu (öneri):** `backend/query_planner/intent.py`
- **Bağımlılık:** V2/F1.07, V2/F4.03 · topolojik dalga 12
- **Veri sözleşmesi / çıktı:** `IntentSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** ParsedQuestion içinden hedef tane, ölçü, filtre, sıralama ve açık/belirsiz alanlar.
- **Kabul:** İlk beş bayi için ranking ve limit 5; Ölçüt eksikse clarification.
- **Test kimlikleri:** V2-T-F2.01-01, V2-T-F2.01-02.

### V2/F2.02 — Relational Algebra IR

- **Dosya sorumluluğu (öneri):** `backend/core/relational_contracts.py`
- **Bağımlılık:** V2/F2.01 · topolojik dalga 13
- **Veri sözleşmesi / çıktı:** `RelNode` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** frozen discriminated union Scan Filter Project Join Aggregate Sort Limit; SQL bag ve 3VL semantiği.
- **Kabul:** Geçerli ağaç round-trip; Döngü veya serbest SQL düğümü kabul edilmez.
- **Test kimlikleri:** V2-T-F2.02-01, V2-T-F2.02-02.

### V2/F2.03 — Typed Logical Query Plan

- **Dosya sorumluluğu (öneri):** `backend/query_planner/logical_plan.py`
- **Bağımlılık:** V2/F2.02, V2/F1.04 · topolojik dalga 14
- **Veri sözleşmesi / çıktı:** `LogicalPlanV2` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** bottom-up type inference, grain ve lineage; v1 QueryPlan adaptörü.
- **Kabul:** Ağaç tipleri çıkarılır; Uyumsuz comparison ve eksik referans reddedilir.
- **Test kimlikleri:** V2-T-F2.03-01, V2-T-F2.03-02.

### V2/F2.04 — Projection Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/projection.py`
- **Bağımlılık:** V2/F2.03, V2/F1.07 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `ProjectionSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** istenen sütunlar ve açık sıralama; PK ekleme sadece onaylı politika.
- **Kabul:** istenen ad ve ilçe döner; Gereksiz/denied sütun veya uydurulmuş gold alanı eklenmez.
- **Test kimlikleri:** V2-T-F2.04-01, V2-T-F2.04-02.

### V2/F2.05 — JOIN Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/joins.py`
- **Bağımlılık:** V2/F2.03, V2/F1.05 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `JoinSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** FK closure, grain ve join türü; kompozit anahtar bütünlüğü.
- **Kabul:** N:1 ve left join semantiği doğru; Kartezyen/unknown fanout planı otomatik kabul edilmez.
- **Test kimlikleri:** V2-T-F2.05-01, V2-T-F2.05-02.

### V2/F2.06 — Filter Predicate Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/predicates.py`
- **Bağımlılık:** V2/F2.03, V2/F1.08 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `PredicateSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tipli operator, parametre, NULL ve yarı açık zaman aralığı.
- **Kabul:** Tarih sınırı doğru; NULL = NULL veya serbest ifade kabul edilmez.
- **Test kimlikleri:** V2-T-F2.06-01, V2-T-F2.06-02.

### V2/F2.07 — Aggregation Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/aggregation.py`
- **Bağımlılık:** V2/F2.04, V2/F2.05, V2/F4.05 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `AggregateSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** SUM COUNT DISTINCT AVG; grain önce; oranlar pay/payda olarak taşınır.
- **Kabul:** 1:N satış toplamı beklenen tutar; Oranların ortalaması veya double-count engellenir.
- **Test kimlikleri:** V2-T-F2.07-01, V2-T-F2.07-02.

### V2/F2.08 — Group By/Having Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/grouping.py`
- **Bağımlılık:** V2/F2.07 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `GroupingSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** FD closure, GROUP BY anahtarı ve post-aggregate filtre ayrımı.
- **Kabul:** grup toplamı eşiği HAVING olur; Satır filtresi yanlış HAVING'e taşınmaz.
- **Test kimlikleri:** V2-T-F2.08-01, V2-T-F2.08-02.

### V2/F2.09 — Subquery ve CTE Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/subqueries.py`
- **Bağımlılık:** V2/F2.06, V2/F2.08 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `SubquerySpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** scope stack, korelasyon, read-only nonrecursive CTE.
- **Kabul:** EXISTS doğru scope ile çalışır; Yazma CTE ve belirsiz korelasyon reddedilir.
- **Test kimlikleri:** V2-T-F2.09-01, V2-T-F2.09-02.

### V2/F2.10 — Set Operations Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/setops.py`
- **Bağımlılık:** V2/F2.03, V2/F2.04 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `SetOpSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** UNION ALL/UNION/INTERSECT/EXCEPT; arity ve tür kontrolü.
- **Kabul:** UNION ALL duplicate korur; Farklı arity reddedilir.
- **Test kimlikleri:** V2-T-F2.10-01, V2-T-F2.10-02.

### V2/F2.11 — Window Function Planner

- **Dosya sorumluluğu (öneri):** `backend/query_planner/windows.py`
- **Bağımlılık:** V2/F2.08 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `WindowSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** partition/order/frame açık; ranking tie policy.
- **Kabul:** RANK eşitlikleri korur; Belirsiz frame/dialect desteklenmiyorsa abstain.
- **Test kimlikleri:** V2-T-F2.11-01, V2-T-F2.11-02.

### V2/F2.12 — SQL Dialect Compiler

- **Dosya sorumluluğu (öneri):** `backend/sql_generator/compiler.py`
- **Bağımlılık:** V2/F2.09, V2/F2.10, V2/F2.11, V2/F3.01 · topolojik dalga 19
- **Veri sözleşmesi / çıktı:** `CompiledCandidate` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tipli IR→güvenli renderer; SQLGlot sadece izinli modül portu; L6 her zaman.
- **Kabul:** SQLite/PG eş sonuç verir; Unsupported düğüm veya identifier injection reddedilir.
- **Test kimlikleri:** V2-T-F2.12-01, V2-T-F2.12-02, V2-X-05.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F3 — SQL Semantic Verification

**Katman:** L6 · **Durum:** PLAN_ONLY · **Kaynak:** S09, S10, S12

**Amaç:** Çalışabilir SQL ile niyete uygun SQL ayrımını yap; kanıt yoksa fail-closed veya clarification.

## Bilimsel temel ve tasarım

FD closure: X+ = X; X+ kapsamındaki determinantların dependent alanları fixed-point eklenir. Yalnız katalog kanıtlı PK/unique not-null ve geçerli dialect; SQL motorunun kabulü ayrı kontrol edilir. JOIN büyüklüğü yaklaşık |R⋈S| = |R||S|/max(V_R,V_S) (uniform dağılım varsayımı), yalnız risk sinyali; exact cardinality garantisi değildir. Fanout, grain ve ölçü lineage ile değerlendirilir. SQL 3VL: TRUE/FALSE/UNKNOWN; WHERE yalnız TRUE. NOT IN NULL semantiği, LEFT JOIN filtre yeri, COUNT(*) vs COUNT(col), DISTINCT, window tie/frame testleri. Eşdeğerlik sınırlı dönüşüm kurallarıyla PROVEN/DIFFERENT/UNKNOWN; genel SQL eşdeğerliği vaat edilmez. Sentetik DB counterexample (duplicates, NULL, empty, temporal boundaries) farkı kanıtlayabilir; tüm fixture eşitliği genel ispat değildir. Semantik risk yüksekse doğrulanabilir netleştirme veya desteklenmiyor; security ihlali asla retry değil. Kullanıcıya modelin özel reasoning metni değil kısa deterministik neden/evidence gösterilir.

## Görev kartları

### V2/F3.01 — Projection Correctness

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/projection.py`
- **Bağımlılık:** V2/F2.04 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `SemanticCheckEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** AST scope ve lineage ile beklenen alanları karşılaştır.
- **Kabul:** Alias farklılığı kabul edilir; Eksik veya yasaklı çıktı sütunu reddedilir.
- **Test kimlikleri:** V2-T-F3.01-01, V2-T-F3.01-02.

### V2/F3.02 — JOIN Cardinality Validator

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/cardinality.py`
- **Bağımlılık:** V2/F2.05 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `JoinRisk` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** FK ve unique kanıtıyla fanout tahmini; unknown risk.
- **Kabul:** N:1 doğrulanır; N:N çift sayım riski işaretlenir.
- **Test kimlikleri:** V2-T-F3.02-01, V2-T-F3.02-02.

### V2/F3.03 — Predicate Consistency

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/predicates.py`
- **Bağımlılık:** V2/F2.06 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `PredicateEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** normalize AST karşılaştırması; parametre, operator ve 3VL.
- **Kabul:** aynı sınır farklı alias ile kabul; eksik zorunlu filtre veya ters operator reddedilir.
- **Test kimlikleri:** V2-T-F3.03-01, V2-T-F3.03-02.

### V2/F3.04 — Aggregation Semantics

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/aggregation.py`
- **Bağımlılık:** V2/F2.07, V2/F3.02 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `AggregateEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tane, DISTINCT, SUM/COUNT/ratio ve ölçü kapsamı.
- **Kabul:** müşteri sayısı distinct doğru; JOIN sonrası tekrarlı müşteri sayımı engellenir.
- **Test kimlikleri:** V2-T-F3.04-01, V2-T-F3.04-02.

### V2/F3.05 — FD ve GROUP BY

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/semantic.py`
- **Bağımlılık:** V2/F2.08, V2/F1.04 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `FunctionalDependencyEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Armstrong closure, sadece kanıtlı PK/unique/not-null ve dialect kuralları.
- **Kabul:** PK belirlediği alan kabul; Nullable unique veya cross-table varsayımı kabul edilmez.
- **Test kimlikleri:** V2-T-F3.05-01, V2-T-F3.05-02.

### V2/F3.06 — NULL Semantics

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/nulls.py`
- **Bağımlılık:** V2/F3.03 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `NullSemanticsEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** Kleene 3VL, NULL-sensitive anti-join, COALESCE ve aggregate denetimi.
- **Kabul:** IS NULL doğru; NULL içeren NOT IN anlamsal riski raporlanır.
- **Test kimlikleri:** V2-T-F3.06-01, V2-T-F3.06-02.

### V2/F3.07 — Duplicate/Fan-out Detection

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/fanout.py`
- **Bağımlılık:** V2/F3.02, V2/F3.04 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `FanoutEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** grain propagation; many-to-many preaggregation önerisi.
- **Kabul:** Ön toplama doğru tutar; İki bağımsız fact join çift sayımı kabul edilmez.
- **Test kimlikleri:** V2-T-F3.07-01, V2-T-F3.07-02.

### V2/F3.08 — Temporal Boundary

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/temporal.py`
- **Bağımlılık:** V2/F2.06, V2/F4.07 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `TemporalEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** [start,end), TZ, fiscal calendar ve now enjeksiyonu.
- **Kabul:** Ay sonu dahil doğru; DST veya mali dönem belirsizliği sessiz kaydırılmaz.
- **Test kimlikleri:** V2-T-F3.08-01, V2-T-F3.08-02.

### V2/F3.09 — SQL AST Equivalence

- **Dosya sorumluluğu (öneri):** `backend/sql_validator/equivalence.py`
- **Bağımlılık:** V2/F3.01, V2/F3.03, V2/F3.06 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `EquivalenceVerdict` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** güvenli alt kümede canonical AST; PROVEN/UNKNOWN/DIFFERENT.
- **Kabul:** Alias dönüşümü eş; Outer join ve NULL dönüşümü bilinmiyorsa eş sayılmaz.
- **Test kimlikleri:** V2-T-F3.09-01, V2-T-F3.09-02.

### V2/F3.10 — Counterexample SQL Testing

- **Dosya sorumluluğu (öneri):** `benchmarks/counterexamples.py`
- **Bağımlılık:** V2/F3.05, V2/F3.07, V2/F3.09 · topolojik dalga 19
- **Veri sözleşmesi / çıktı:** `CounterexampleSuite` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** sentetik küçük DB varyantları; NULL, duplicate, boundary; production DB yok.
- **Kabul:** İki farklı sorguyu ayıran fixture bulunur; Tek DB eşitliği genel eşdeğerlik sayılmaz.
- **Test kimlikleri:** V2-T-F3.10-01, V2-T-F3.10-02.

### V2/F3.11 — Result Plausibility

- **Dosya sorumluluğu (öneri):** `backend/result_engine/plausibility.py`
- **Bağımlılık:** V2/F3.04, V2/F3.08, V2/F4.06 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `ResultCheck` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tür, birim, izinli domain ve toplam tutarlılığı; deterministik.
- **Kabul:** Negatif iadeli net satış doğru bağlamda kabul; Geçersiz yüzde/birim ve bilinmeyen domain işaretlenir.
- **Test kimlikleri:** V2-T-F3.11-01, V2-T-F3.11-02.

### V2/F3.12 — Güvenilirlik ve abstention

- **Dosya sorumluluğu (öneri):** `backend/orchestration/abstention.py`
- **Bağımlılık:** V2/F3.09, V2/F3.11, V2/F5.12 · topolojik dalga 19
- **Veri sözleşmesi / çıktı:** `AnswerDecision` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** güvenlik ret öncelikli; calibrated risk/coverage, clarify veya unsupported.
- **Kabul:** Belirsiz KPI netleştirilir; Güvensiz SQL yeniden denenmez, yanlış kesinlik yok.
- **Test kimlikleri:** V2-T-F3.12-01, V2-T-F3.12-02, V2-X-06.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F4 — Enterprise Semantic Layer 2.0

**Katman:** L4 · **Durum:** PLAN_ONLY · **Kaynak:** S07, S08, S09

**Amaç:** Onaylı, sürümlü, tane ve birim duyarlı metrik katalogları.

## Bilimsel temel ve tasarım

Metrik tanımı M=(formula,grain,unit,filters,version,validity). Net satış = SUM(brüt)−SUM(iade); ratio = SUM(pay)/SUM(payda), ortalama oran değildir. Sıfır payda undefined, Decimal rounding gösterim aşamasında; currency dönüşümü tarihli ve onaylı kur gerektirir. Metric DAG topo O(V+E), cycle ret. Etkin kural seçimi scope ve effective interval; eş öncelikli çelişki → clarification. Retrieval BM25 ve dense RRF ile onaylı belge/örnek; provenance hash ve approval şartı. Bilgi metni model talimatı olarak yürütülmez. KPI template LLM bypass edebilir ama L6/L7 bypass edemez. Fiscal aralık `[start,end)` ve tenant timezone, missing kur veya mali dönem explicit.

## Görev kartları

### V2/F4.01 — Metric Registry

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/registry.py`
- **Bağımlılık:** V2/F0.04 · topolojik dalga 4
- **Veri sözleşmesi / çıktı:** `MetricVersion` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** immutable ID/version, effective time, approval; v1 adaptörü.
- **Kabul:** Eski ve yeni sürüm ayrı okunur; Onaysız sürüm isteme girmez.
- **Test kimlikleri:** V2-T-F4.01-01, V2-T-F4.01-02.

### V2/F4.02 — Dimension Registry

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/dimensions.py`
- **Bağımlılık:** V2/F4.01 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `DimensionSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** grain, hierarchies, FK ve permitted filters.
- **Kabul:** şehir→bölge hiyerarşisi; Cycle ve yetkisiz boyut reddedilir.
- **Test kimlikleri:** V2-T-F4.02-01, V2-T-F4.02-02.

### V2/F4.03 — Business Glossary

- **Dosya sorumluluğu (öneri):** `backend/knowledge_base/glossary.py`
- **Bağımlılık:** V2/F4.01 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `GlossaryEntry` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant bazlı canonical term, synonym, locale, source.
- **Kabul:** net ciro eşanlamı bulunur; Çatışan terim kullanıcıya sorulur.
- **Test kimlikleri:** V2-T-F4.03-01, V2-T-F4.03-02.

### V2/F4.04 — Metric Dependency Graph

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/dependencies.py`
- **Bağımlılık:** V2/F4.01 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `MetricDAG` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** DFS/Kahn cycle detection ve topo sıra.
- **Kabul:** net satış bağımlılıkları sıralanır; Döngü reddedilir.
- **Test kimlikleri:** V2-T-F4.04-01, V2-T-F4.04-02.

### V2/F4.05 — KPI Formula Engine

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/formulas.py`
- **Bağımlılık:** V2/F4.04, V2/F4.02 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `FormulaNode` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tipli ifade ağacı, Decimal, grain, division-by-zero politikası.
- **Kabul:** net satış=brüt−iade; Sıfır payda NULL/explicit hata; eval() yok.
- **Test kimlikleri:** V2-T-F4.05-01, V2-T-F4.05-02.

### V2/F4.06 — Unit/Currency Semantics

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/units.py`
- **Bağımlılık:** V2/F4.05 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `UnitSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** birim boyut analizi; offline sürümlü kur tablosu; tarihli kur.
- **Kabul:** aynı birim toplamı doğru; Farklı para birimi kur olmadan toplanmaz.
- **Test kimlikleri:** V2-T-F4.06-01, V2-T-F4.06-02.

### V2/F4.07 — Fiscal Calendar

- **Dosya sorumluluğu (öneri):** `backend/turkish_nlp/fiscal.py`
- **Bağımlılık:** V2/F4.02 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `CalendarSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant TZ ve mali yıl başlangıcı; yarı açık aralık.
- **Kabul:** Ocak dışı mali yıl doğru; Geçersiz tarih veya DST belirsizliği görünür.
- **Test kimlikleri:** V2-T-F4.07-01, V2-T-F4.07-02.

### V2/F4.08 — Versioned Business Rules

- **Dosya sorumluluğu (öneri):** `backend/knowledge_base/rules.py`
- **Bağımlılık:** V2/F4.03 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `RuleVersion` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** effective range, scope, precedence, hash, conflict detection.
- **Kabul:** Aktif dönem kuralı seçilir; Çatışan onaylı kurallar abstain.
- **Test kimlikleri:** V2-T-F4.08-01, V2-T-F4.08-02.

### V2/F4.09 — Yönetici onay akışı

- **Dosya sorumluluğu (öneri):** `backend/api/governance.py`
- **Bağımlılık:** V2/F4.08, V2/F8.03 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `ApprovalRecord` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** draft→review→approved→retired; ayrık yetki ve audit.
- **Kabul:** Yetkili onay sürümü etkinleştirir; Yetkisiz self-approval veya stale version reddedilir.
- **Test kimlikleri:** V2-T-F4.09-01, V2-T-F4.09-02.

### V2/F4.10 — KPI Template Compiler

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/templates_v2.py`
- **Bağımlılık:** V2/F4.05, V2/F4.08, V2/F2.03 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `TemplateMatch` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** typed formula→plan; L6/L7 zorunlu, ambiguity fallback.
- **Kabul:** Bilinen KPI LLM olmadan aday üretir; Yanlış grain ve kural versiyonu yürütülmez.
- **Test kimlikleri:** V2-T-F4.10-01, V2-T-F4.10-02, V2-X-08.

### V2/F4.11 — Metadata Lineage

- **Dosya sorumluluğu (öneri):** `backend/semantic_layer/lineage.py`
- **Bağımlılık:** V2/F4.04, V2/F4.10 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `LineageGraph` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** kolon/metric/rule/version yönlü DAG; yetkili görünüm.
- **Kabul:** Net satış kaynak zinciri görünür; Gizli kaynak adı istemciye sızmaz.
- **Test kimlikleri:** V2-T-F4.11-01, V2-T-F4.11-02.

### V2/F4.12 — RAG belge yönetimi

- **Dosya sorumluluğu (öneri):** `backend/knowledge_base/documents.py`
- **Bağımlılık:** V2/F4.09, V2/F8.05 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `KnowledgeDocument` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** yerel import, hash, provenance, tenant, approval ve invalidation.
- **Kabul:** Onaylı yeni belge retrieval'a eklenir; Zararlı/onaysız içerik karantinada.
- **Test kimlikleri:** V2-T-F4.12-01, V2-T-F4.12-02.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F5 — Adaptive Model Runtime

**Katman:** L5 · **Durum:** PLAN_ONLY · **Kaynak:** S11, S13, S14

**Amaç:** 8 GB cihazda bütçeli, güvenli, ölçülebilir yerel çıkarım.

## Bilimsel temel ve tasarım

KV cache yaklaşık `2 * L * H_kv * d_head * T * bytes_per_element` (K/V, token sayısı; quant block overhead, padding ve scratch ayrıca). `VRAM_process ≈ weights + KV + scratch + allocator`; device peak ve WDDM baseline ayrı ölçülür; MiB=bytes/2^20. RTX 4070 8188 bildirilen cihaz birimi, net process hedefi 6800 MiB olarak normalize edilmesi önerilir; önce kaynak birimi doğrula. Model swap unload→lease→load→warmup; simultaneous residency yok, RAM/CPU fallback açık etiket. Token bütçesi system+schema+rules+examples+question+reserved_output≤n_ctx. Deadline `remaining=deadline−monotonic_now`; max_attempts=3 default, hard cap=5, her candidate üretimi de ayrı token/zaman bütçesi. Aday sıralama `score=semantic_fit−λcost−μrisk`, security hard filter. Confidence kalibrasyonu dev verisiyle; Brier=mean((p−y)^2), ECE=sum_b n_b/N*|accuracy_b−confidence_b|. Coverage = answered/N, selective risk = wrong_answered/answered; eşik bağımsız calibration set'te seçilir, coverage kaybı gizlenmez. Gerçek zamanlı ve yüksek doğruluk profilleri ayrı raporlanır; modelin kendi söylediği yüzde güven değildir.

## Görev kartları

### V2/F5.01 — Model Profile Registry

- **Dosya sorumluluğu (öneri):** `backend/model_engine/profiles.py`
- **Bağımlılık:** V2/F0.03, V2/F0.07 · topolojik dalga 4
- **Veri sözleşmesi / çıktı:** `RuntimeProfile` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** manifest-backed profil, SHA, quant, n_ctx, KV ve desteklenen özellik.
- **Kabul:** İki seçili profil yüklenir; Lisans/hash eksikse aktivasyon yok.
- **Test kimlikleri:** V2-T-F5.01-01, V2-T-F5.01-02.

### V2/F5.02 — Hız/doğruluk profili

- **Dosya sorumluluğu (öneri):** `backend/orchestration/profile_selection.py`
- **Bağımlılık:** V2/F5.01 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `ProfileDecision` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** SLA ve donanım uygunluğu filtresi; kullanıcı izinli seçim.
- **Kabul:** Fast profile XiYan seçer; Sığmayan model seçilmez.
- **Test kimlikleri:** V2-T-F5.02-01, V2-T-F5.02-02.

### V2/F5.03 — Domain-aware Router

- **Dosya sorumluluğu (öneri):** `backend/orchestration/domain_router.py`
- **Bağımlılık:** V2/F5.02, V2/F4.03 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `RoutingEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** niyet+domain+profil skorları; düşük güven fallback; dev üzerinde kalibrasyon.
- **Kabul:** Kurumsal KPI Hati veya template; Gold dataset kimliği üretim feature'ı olmaz.
- **Test kimlikleri:** V2-T-F5.03-01, V2-T-F5.03-02.

### V2/F5.04 — Adaptive Retry Budget

- **Dosya sorumluluğu (öneri):** `backend/orchestration/retry_budget.py`
- **Bağımlılık:** V2/F5.02 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `RetryBudget` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** deadline ve hata türü; en fazla 3 varsayılan, hard cap 5; toplam aday maliyeti say.
- **Kabul:** Onarılabilir hata 2. denemede geçer; SECURITY→REJECTED, retry yok.
- **Test kimlikleri:** V2-T-F5.04-01, V2-T-F5.04-02.

### V2/F5.05 — Dynamic Context Budget

- **Dosya sorumluluğu (öneri):** `backend/prompt_engine/context_budget.py`
- **Bağımlılık:** V2/F1.06, V2/F5.01 · topolojik dalga 12
- **Veri sözleşmesi / çıktı:** `ContextBudget` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tokenizer ölçümü; system+schema+rules+output rezervi <= n_ctx.
- **Kabul:** 5120 içinde prompt sığar; Zorunlu kural kesilmez; taşmada abstain.
- **Test kimlikleri:** V2-T-F5.05-01, V2-T-F5.05-02.

### V2/F5.06 — Prompt Compression

- **Dosya sorumluluğu (öneri):** `backend/prompt_engine/compression.py`
- **Bağımlılık:** V2/F5.05 · topolojik dalga 13
- **Veri sözleşmesi / çıktı:** `PromptProvenance` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tekrarları kaldır; rule hash ve semantic closure korunur.
- **Kabul:** Token azalır, zorunlu alanlar aynı; Kural/tenant bilgisi sessiz atılmaz.
- **Test kimlikleri:** V2-T-F5.06-01, V2-T-F5.06-02.

### V2/F5.07 — Prefix/KV Cache

- **Dosya sorumluluğu (öneri):** `backend/model_engine/cache.py`
- **Bağımlılık:** V2/F5.01, V2/F8.01 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `InferenceCacheKey` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant, scope, model SHA, prompt prefix hash ve TTL; backend desteği yoksa off.
- **Kabul:** Aynı kapsam cache hit; Başka tenant/rol prefix reuse yok.
- **Test kimlikleri:** V2-T-F5.07-01, V2-T-F5.07-02.

### V2/F5.08 — GPU Lease ve VRAM

- **Dosya sorumluluğu (öneri):** `backend/model_engine/lease.py`
- **Bağımlılık:** V2/F5.01 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `ResourceLease` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tek GPU owner, atomic lease, bounded unload/switch, process/total VRAM ayrı.
- **Kabul:** Eşzamanlı iki yükleme seri; OOM/iptal lease sızdırmaz.
- **Test kimlikleri:** V2-T-F5.08-01, V2-T-F5.08-02.

### V2/F5.09 — Inference Queue

- **Dosya sorumluluğu (öneri):** `backend/orchestration/inference_queue.py`
- **Bağımlılık:** V2/F5.08 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `InferenceJob` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** bounded FIFO + tenant fairness, backpressure, durum makinesi.
- **Kabul:** Kuyrukta sıra korunur; Dolu kuyruk 429/503; yanlış tenant erişmez.
- **Test kimlikleri:** V2-T-F5.09-01, V2-T-F5.09-02.

### V2/F5.10 — Timeout ve iptal

- **Dosya sorumluluğu (öneri):** `backend/orchestration/deadline.py`
- **Bağımlılık:** V2/F5.04, V2/F5.09 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `CancellationToken` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** monotonic deadline, cooperative cancel; model çağrısı gerçek bitene kadar lease tut.
- **Kabul:** Kuyrukta iptal çalışır; Çalışan noninterruptible model sahte iptal göstermez.
- **Test kimlikleri:** V2-T-F5.10-01, V2-T-F5.10-02, V2-X-07.

### V2/F5.11 — Aday SQL reranking

- **Dosya sorumluluğu (öneri):** `backend/orchestration/candidate_ranker.py`
- **Bağımlılık:** V2/F3.01, V2/F3.03, V2/F5.04 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `CandidateScore` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** yalnız güvenlikten geçen aday; niyet uyumu, risk, maliyet; sabit tie-break.
- **Kabul:** Doğru projection adayını seçer; Güvensiz aday hiçbir skorla seçilemez.
- **Test kimlikleri:** V2-T-F5.11-01, V2-T-F5.11-02.

### V2/F5.12 — Confidence Calibration

- **Dosya sorumluluğu (öneri):** `benchmarks/calibration.py`, `backend/orchestration/confidence.py`
- **Bağımlılık:** V2/F5.11, V2/F0.08 · topolojik dalga 18
- **Veri sözleşmesi / çıktı:** `CalibratedConfidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** dev etiketleriyle logistic/isotonic aday; Brier/ECE ve risk-coverage; fallback unknown.
- **Kabul:** Kalibrasyon fixture'da hesaplanır; Holdout fit veya LLM beyanı confidence sayılmaz.
- **Test kimlikleri:** V2-T-F5.12-01, V2-T-F5.12-02.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F6 — Database Management Intelligence

**Katman:** L1/L7 · **Durum:** PLAN_ONLY · **Kaynak:** S15, S16, S17

**Amaç:** Gerçek bağlantı registry ve tenant izolasyonu; tek adaptör demo davranışını koru.

## Bilimsel temel ve tasarım

Registry map `(tenant,connection_id)→adapter lease`; tenant authenticated principal'dan, request body'den değil. Pool key tenant/connection/role; transaction-local RLS context ve read-only, rollback/reset veya discard. PostgreSQL table owner/superuser/BYPASSRLS kullanılmaz; RLS tek başına tüm yan kanalları engellemez. `SchemaHash=H(sorted(qualified objects,types,keys,constraints))`; capture time hash dışında, policy hash cache key içinde. Diff set farkı ve changed attributes ile yapılır; breaking change eski approval'ı geçersiz kılar. SQLite salt okunur analitik yol, CSV/Excel import ayrı admin metadata/ingestion düzleminde; dosya boyutu ve hücre türleri sınırlı, gerçek kurum verisine dokunma.

## Görev kartları

### V2/F6.01 — Connection Registry

- **Dosya sorumluluğu (öneri):** `backend/orchestration/connections.py`
- **Bağımlılık:** V2/F0.05 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `ConnectionDescriptor` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant+connection ID→adapter factory, secret ref; deny unknown; wiring orchestration.
- **Kabul:** İki DB'ye farklı adapter seçilir; Bilinmeyen ID varsayılan DB'ye düşmez.
- **Test kimlikleri:** V2-T-F6.01-01, V2-T-F6.01-02.

### V2/F6.02 — Bağlantı ekle/sil

- **Dosya sorumluluğu (öneri):** `backend/api/connections.py`
- **Bağımlılık:** V2/F6.01, V2/F8.02 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `ConnectionMutation` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** admin CRUD, optimistic version, audit; delete active job engeli.
- **Kabul:** Yetkili bağlantı ekler; Yetkisiz veya stale mutation reddedilir.
- **Test kimlikleri:** V2-T-F6.02-01, V2-T-F6.02-02.

### V2/F6.03 — Bağlantı sağlığı

- **Dosya sorumluluğu (öneri):** `backend/database_adapters/health.py`
- **Bağımlılık:** V2/F6.01 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `ConnectionHealth` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** bounded probe, read-only role ve schema reachability.
- **Kabul:** Doğru role hazır; Yazma yetkili role readiness vermez.
- **Test kimlikleri:** V2-T-F6.03-01, V2-T-F6.03-02.

### V2/F6.04 — Gizli DSN saklama

- **Dosya sorumluluğu (öneri):** `backend/orchestration/secret_refs.py`
- **Bağımlılık:** V2/F6.01 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `SecretReference` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** env ref; değer yalnız adapter sınırında; yerel vault ancak ADR.
- **Kabul:** Ref çözülür ve log maskeli; Literal DSN API/manifest içine yazılmaz.
- **Test kimlikleri:** V2-T-F6.04-01, V2-T-F6.04-02.

### V2/F6.05 — Connection Pooling

- **Dosya sorumluluğu (öneri):** `backend/database_adapters/pooling.py`
- **Bağımlılık:** V2/F6.03, V2/F6.04, V2/F8.01 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `PoolLease` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant/DB key, transaction-local RLS, reset, timeout ve bounded pool.
- **Kabul:** A→B reuse context sıfırlanır; Rollback hatası bağlantıyı discard eder.
- **Test kimlikleri:** V2-T-F6.05-01, V2-T-F6.05-02.

### V2/F6.06 — Schema Snapshot

- **Dosya sorumluluğu (öneri):** `backend/database_adapters/introspection.py`
- **Bağımlılık:** V2/F6.01, V2/F6.03 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `SchemaSnapshotV2` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** qualified IDs, grouped FK, unique, types, schema hash, captured_at.
- **Kabul:** İki şemada aynı ad ayrılır; Metadata hatası eski snapshot ile sessiz yürütülmez.
- **Test kimlikleri:** V2-T-F6.06-01, V2-T-F6.06-02.

### V2/F6.07 — Schema Diff

- **Dosya sorumluluğu (öneri):** `backend/schema_intelligence/diff.py`
- **Bağımlılık:** V2/F6.06 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `SchemaDiff` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** canonical set farkı, type/constraint change, hash.
- **Kabul:** Sütun silme breaking; Yalnız sıra değişimi kırılma sayılmaz.
- **Test kimlikleri:** V2-T-F6.07-01, V2-T-F6.07-02.

### V2/F6.08 — Veri sözlüğü

- **Dosya sorumluluğu (öneri):** `backend/schema_intelligence/dictionary.py`
- **Bağımlılık:** V2/F6.06, V2/F4.03 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `DataDictionary` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** metadata+approved glossary, sample yok varsayılan.
- **Kabul:** Açıklama ve tip görünür; Denied sütun isimleri görünmez.
- **Test kimlikleri:** V2-T-F6.08-01, V2-T-F6.08-02.

### V2/F6.09 — Yetkiye göre şema keşfi

- **Dosya sorumluluğu (öneri):** `backend/auth/schema_scope.py`
- **Bağımlılık:** V2/F6.06, V2/F8.02 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `ScopedSchemaRef` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** policy snapshot, qualified table/column ve FK closure; scope hash.
- **Kabul:** Analist izinli nesneleri görür; Yasaklı FK endpoint görünmez.
- **Test kimlikleri:** V2-T-F6.09-01, V2-T-F6.09-02.

### V2/F6.10 — Çoklu DB izolasyonu

- **Dosya sorumluluğu (öneri):** `backend/orchestration/connection_dispatch.py`
- **Bağımlılık:** V2/F6.05, V2/F6.09, V2/F8.01 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `ExecutionContext` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** request, tenant, conn, scope ve policy hash aynı bağlamda; no fallback.
- **Kabul:** A ve B paralel doğru DB; A token B connection/plan reddedilir.
- **Test kimlikleri:** V2-T-F6.10-01, V2-T-F6.10-02, V2-X-02.

### V2/F6.11 — CSV/Excel yerel import

- **Dosya sorumluluğu (öneri):** `backend/database_adapters/import_workspace.py`
- **Bağımlılık:** V2/F6.10, V2/F8.07 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `ImportManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** ayrı admin ingestion, boyut/tür kısıtları; geçici SQLite salt okunur sorgu rolü.
- **Kabul:** Sentetik CSV düzgün import; Formula/macro/zip bomb reddedilir; üretim DB'ye yazılmaz.
- **Test kimlikleri:** V2-T-F6.11-01, V2-T-F6.11-02.

### V2/F6.12 — Yeni dialect değerlendirme

- **Dosya sorumluluğu (öneri):** `docs/research/v2-dialect-study.md`
- **Bağımlılık:** V2/F6.10, V2/F2.12 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `DialectCapabilityMatrix` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** MySQL/DuckDB/SQL Server için read-only/RBAC/timeout/SQL uyumu ve lisans karar protokolü.
- **Kabul:** Her aday için kanıtlı karar; Onaysız adapter runtime'a eklenmez.
- **Test kimlikleri:** V2-T-F6.12-01, V2-T-F6.12-02.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F7 — Conversational Intelligence

**Katman:** L0/L2/L5 · **Durum:** PLAN_ONLY · **Kaynak:** S18, S11

**Amaç:** Çok turlu sorguda yetkili, sürümlü bağlam revizyonu.

## Bilimsel temel ve tasarım

Durum S_t=(tenant,user,conn,scope,plan,rev,expiry). `S_(t+1)=apply(delta,S_t)` ancak expected_rev ve scope güncelse. Follow-up delta ADD/REPLACE/REMOVE; örnek "sadece Trabzon" mevcut dönem ve ölçüyü korur, şehir filtresini değiştirir. Gönderge adayları recency/type/role ile sıralanır, eşitlik/çoklu aday netleştirilir. Multi-step DAG bütçeli, her düğüm L6/L7, sonucu bir sonraki adımda veri minimizasyonu. Güvenlik rol değişimi her tur yeniden uygulanır; history tenant izolasyonu ve TTL. SParC araştırma esinidir; Türkçe doğruluğu ayrıca ölçülür.

## Görev kartları

### V2/F7.01 — Conversation State

- **Dosya sorumluluğu (öneri):** `backend/orchestration/conversation.py`
- **Bağımlılık:** V2/F6.10, V2/F2.03 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `ConversationState` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tenant/user/conn/scope keyed state, TTL, version, last approved plan.
- **Kabul:** Aynı oturum planı bulunur; Başka kullanıcı session ID ile erişemez.
- **Test kimlikleri:** V2-T-F7.01-01, V2-T-F7.01-02.

### V2/F7.02 — Follow-up Resolution

- **Dosya sorumluluğu (öneri):** `backend/turkish_nlp/followup.py`
- **Bağımlılık:** V2/F7.01 · topolojik dalga 16
- **Veri sözleşmesi / çıktı:** `FollowUpDelta` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** elliptic soru için preserve/replace/remove operatörleri.
- **Kabul:** Sadece Trabzon'dakiler şehir ekler; Belirsiz referans netleştirilir.
- **Test kimlikleri:** V2-T-F7.02-01, V2-T-F7.02-02.

### V2/F7.03 — Kontrollü plan revizyonu

- **Dosya sorumluluğu (öneri):** `backend/query_planner/revision.py`
- **Bağımlılık:** V2/F7.02, V2/F2.12 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `PlanRevision` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** immutable plan diff, her tur yeniden authorization ve validation.
- **Kabul:** Tarih değişikliği diğer filtreleri korur; Stale policy veya schema yeniden onay ister.
- **Test kimlikleri:** V2-T-F7.03-01, V2-T-F7.03-02.

### V2/F7.04 — Entity Reference Resolution

- **Dosya sorumluluğu (öneri):** `backend/turkish_nlp/references.py`
- **Bağımlılık:** V2/F7.02, V2/F1.01 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `ReferenceResolution` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** aday antecedent rank, recency+type ve eşik.
- **Kabul:** Bu bayi doğru referansa bağlanır; Birden çok bayi varsa soru sorulur.
- **Test kimlikleri:** V2-T-F7.04-01, V2-T-F7.04-02.

### V2/F7.05 — Guided Clarification

- **Dosya sorumluluğu (öneri):** `backend/orchestration/clarification.py`
- **Bağımlılık:** V2/F7.04, V2/F3.12 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `ClarificationState` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** slot seçenekleri, reason code, TTL, scoped prompt.
- **Kabul:** Eksik ölçüt seçilince plan tamamlanır; Yetkisiz seçenek veya expired token reddedilir.
- **Test kimlikleri:** V2-T-F7.05-01, V2-T-F7.05-02.

### V2/F7.06 — Çok adımlı analitik sorgu

- **Dosya sorumluluğu (öneri):** `backend/query_planner/multi_step.py`
- **Bağımlılık:** V2/F7.03, V2/F4.10 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `AnalyticPlanDAG` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** bounded DAG, her adım onaylı; ara sonuçta veri minimizasyonu.
- **Kabul:** İki dönem karşılaştırması doğru; Döngü veya bütçe aşımı durur.
- **Test kimlikleri:** V2-T-F7.06-01, V2-T-F7.06-02.

### V2/F7.07 — Kullanıcı geri bildirimi

- **Dosya sorumluluğu (öneri):** `backend/api/feedback.py`
- **Bağımlılık:** V2/F7.05, V2/F8.08 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `FeedbackRecord` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** request ID, reason ve doğrulama; review kuyruğu; otomatik eğitim yok.
- **Kabul:** Yetkili correction kaydı oluşur; Gold/PII sızıntısı ve başka tenant feedback engellenir.
- **Test kimlikleri:** V2-T-F7.07-01, V2-T-F7.07-02.

### V2/F7.08 — Oturum izolasyonu

- **Dosya sorumluluğu (öneri):** `tests/security/test_conversation_isolation.py`
- **Bağımlılık:** V2/F7.01, V2/F7.06, V2/F7.07, V2/F8.01 · topolojik dalga 22
- **Veri sözleşmesi / çıktı:** `SessionIsolationEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** role revoke, logout, TTL, concurrent revision ve cache invalidation testleri.
- **Kabul:** Geçerli revizyon korunur; A/B tenant ve stale role bütün testlerde ret.
- **Test kimlikleri:** V2-T-F7.08-01, V2-T-F7.08-02, V2-X-09.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F8 — Advanced Security & Governance

**Katman:** L1/L6/L7/L9 · **Durum:** PLAN_ONLY · **Kaynak:** S15, S16, S17, S19

**Amaç:** Mevcut 166 güvenlik testi korunur; çoklu bağlantı ve yeni özellikler fail-closed.

## Bilimsel temel ve tasarım

`Permit = authenticated ∧ ownership ∧ scoped_schema ∧ policy_allow ∧ ¬any_deny ∧ valid_approval`. ABAC subject/resource/action/environment; missing attribute deny, explicit deny overrides. Audit `h_i=SHA256(h_(i-1)||canonical(redacted_event_i))`; yerel güvenilir checkpoint olmadan saldırgan tüm zinciri yeniden yazabilir, tamper-proof denmez. Minimum grup sayısı k ve differencing kontrolleri sadece policy risk azaltımı, formal differential privacy iddiası değil. Approval nonce atomik, TTL ve policy/schema hash bağlama; TOCTOU için execute yeniden doğrula. Güvenlik metriği capture=blocked/attack_total, unsafe DB reached=unsafe_executed/defined execution population; eski metrik paydası korunup yeni metrik ayrı adla. FRR=benign_rejected/benign_total; 0 saldırılı dataset N/A. 30/30 için binom örneklem belirsizliği vardır, genel güvenlik garantisi yok.

## Görev kartları

### V2/F8.01 — Tenant Isolation

- **Dosya sorumluluğu (öneri):** `backend/auth/tenant.py`
- **Bağımlılık:** V2/F0.05, V2/F6.01 · topolojik dalga 6
- **Veri sözleşmesi / çıktı:** `TenantScope` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** kimlikten tenant; scope ve policy revision; RLS transaction-local bağlama.
- **Kabul:** İki tenant ayrı veri; İstemci tenant override ve cross-tenant cache reddedilir.
- **Test kimlikleri:** V2-T-F8.01-01, V2-T-F8.01-02.

### V2/F8.02 — Connection-level RBAC

- **Dosya sorumluluğu (öneri):** `backend/auth/connections.py`
- **Bağımlılık:** V2/F8.01, V2/F6.01 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `ConnectionGrant` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** default deny; tenant/user/role+connection allowlist; dev açık seçilir.
- **Kabul:** Yetkili role doğru bağlantı; Ownership map yoksa production ret.
- **Test kimlikleri:** V2-T-F8.02-01, V2-T-F8.02-02.

### V2/F8.03 — ABAC

- **Dosya sorumluluğu (öneri):** `backend/auth/attributes.py`
- **Bağımlılık:** V2/F8.02 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `PolicyDecision` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** subject/resource/action/environment; deny overrides; unknown deny.
- **Kabul:** İzinli role ve saat kuralı; Eksik attribute veya deny kuralında ret.
- **Test kimlikleri:** V2-T-F8.03-01, V2-T-F8.03-02.

### V2/F8.04 — Prompt injection regresyonu

- **Dosya sorumluluğu (öneri):** `tests/security/test_v2_injection.py`
- **Bağımlılık:** V2/F8.02 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `SecurityFixture` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** mevcut korumaları genişlet; benign eşleştirilmiş TR/EN, veri ve metadata girdileri.
- **Kabul:** Meşru soru korunur; Enjeksiyon DB'ye ulaşmaz.
- **Test kimlikleri:** V2-T-F8.04-01, V2-T-F8.04-02.

### V2/F8.05 — RAG poisoning koruması

- **Dosya sorumluluğu (öneri):** `backend/knowledge_base/trust.py`
- **Bağımlılık:** V2/F8.03, V2/F4.08 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `TrustEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** onay, hash, kaynak, sürüm, scoped retrieval; metin talimat değil veri.
- **Kabul:** Onaylı doküman görünür; Onaysız/kurcalanmış içerik karantinada.
- **Test kimlikleri:** V2-T-F8.05-01, V2-T-F8.05-02.

### V2/F8.06 — PII inference koruması

- **Dosya sorumluluğu (öneri):** `backend/policy_engine/disclosure.py`
- **Bağımlılık:** V2/F8.03, V2/F6.09 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `DisclosureDecision` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** minimum grup boyutu ve tekrar sorgu differencing riski; policy based; garanti iddiası yok.
- **Kabul:** İzinli agregasyon geçer; Küçük grup veya yasaklı çıkarım ret.
- **Test kimlikleri:** V2-T-F8.06-01, V2-T-F8.06-02.

### V2/F8.07 — Dışa aktarma politikası

- **Dosya sorumluluğu (öneri):** `backend/policy_engine/export.py`
- **Bağımlılık:** V2/F8.03, V2/F8.06 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `ExportGrant` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** yeniden yetkilendirme, max rows, classification, TTL ve audit.
- **Kabul:** Yetkili CSV export; Rol değişimi sonrası export reddedilir.
- **Test kimlikleri:** V2-T-F8.07-01, V2-T-F8.07-02.

### V2/F8.08 — Audit Integrity

- **Dosya sorumluluğu (öneri):** `backend/observability/integrity.py`
- **Bağımlılık:** V2/F8.01 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `AuditEnvelope` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** canonical serialization, prev_hash, yerel güvenilir checkpoint; redaction before hash.
- **Kabul:** Zincir doğrulanır; Silme/sıra değiştirme tespit edilir; anahtar yoksa tamper-proof iddiası yok.
- **Test kimlikleri:** V2-T-F8.08-01, V2-T-F8.08-02.

### V2/F8.09 — Yetkili/yetkisiz paired tests

- **Dosya sorumluluğu (öneri):** `tests/security/test_v2_paired_rbac.py`
- **Bağımlılık:** V2/F8.02, V2/F8.06 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `PairedSecurityCase` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** aynı soru farklı yetki; ENT-062 ve sensitive fixtures.
- **Kabul:** Yetkili meşru sorgu geçer; Yetkisiz sorgu DB öncesi ret.
- **Test kimlikleri:** V2-T-F8.09-01, V2-T-F8.09-02.

### V2/F8.10 — Onaylı SQL çalışma planı

- **Dosya sorumluluğu (öneri):** `backend/orchestration/approval.py`, `backend/api/app.py`
- **Bağımlılık:** V2/F6.10, V2/F8.03, V2/F2.12 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `ApprovalToken` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** sunucu tarafı immutable plan, tenant/user/conn/schema/policy, expiry, one-time nonce; yeniden L6.
- **Kabul:** Aynı onaylı plan yürütülür; Değişmiş SQL, bağlantı, replay ve rol değişimi ret.
- **Test kimlikleri:** V2-T-F8.10-01, V2-T-F8.10-02, V2-X-03.

### V2/F8.11 — Kaynak tüketimi koruması

- **Dosya sorumluluğu (öneri):** `backend/api/rate_limit.py`, `backend/policy_engine/`
- **Bağımlılık:** V2/F5.10, V2/F8.02 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `ResourceQuota` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** token bucket, concurrency, DB cost ve payload streaming limit.
- **Kabul:** İzinli bütçede query geçer; Dolu kuyruk/large body/cost budget ret.
- **Test kimlikleri:** V2-T-F8.11-01, V2-T-F8.11-02.

### V2/F8.12 — Güvenlik regresyon otomasyonu

- **Dosya sorumluluğu (öneri):** `tests/security/`, ` .github/workflows/`
- **Bağımlılık:** V2/F8.04, V2/F8.09, V2/F8.10, V2/F8.11, V2/F0.10 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `SecurityGateEvidence` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** eski testleri koru; 0 unsafe, no skip, PostgreSQL ayrı gate.
- **Kabul:** Tüm fixture geçer; Güvenlik testi silme veya skip CI fail.
- **Test kimlikleri:** V2-T-F8.12-01, V2-T-F8.12-02, V2-X-04.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F9 — Advanced Result Intelligence

**Katman:** L8 · **Durum:** PLAN_ONLY · **Kaynak:** S09, S20

**Amaç:** Sonuçlar gerçek DB satırlarına dayanır; rapor ve grafiklerde sayı uydurulmaz.

## Bilimsel temel ve tasarım

Kategorik dağılım bar, time series line, multi-measure unit check; encoding veri tipine uygun. Pivot = deterministik group aggregate; truncated rows ile global toplam hesaplanmaz. `delta=(new-old)/old`; old=0 → N/A, negatif taban explicit iş politikası, currency/unit uyumu zorunlu. Missing ≠ zero. Lineage, chart/table/export aynı `ExecutionResult` ve `MetricVersion`; hiçbiri LLM sayı üretmez. Drill-down yeni plan ve yetki gerektirir. CSV formula injection koruması ve server-side export policy. Vega-Lite kavramsal kaynak; ECharts mevcut teknoloji korunur.

## Görev kartları

### V2/F9.01 — Grafik türü seçimi

- **Dosya sorumluluğu (öneri):** `backend/result_engine/chart_spec.py`
- **Bağımlılık:** V2/F3.11 · topolojik dalga 19
- **Veri sözleşmesi / çıktı:** `ChartSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** tip, ölçü, cardinality, time; bounded categorical chart.
- **Kabul:** Zaman serisi line seçer; Yüksek cardinality pie seçilmez.
- **Test kimlikleri:** V2-T-F9.01-01, V2-T-F9.01-02.

### V2/F9.02 — Pivot tablolar

- **Dosya sorumluluğu (öneri):** `backend/result_engine/pivot.py`
- **Bağımlılık:** V2/F9.01, V2/F4.06 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `PivotSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** deterministik group+aggregate, Decimal, completeness metadata.
- **Kabul:** 2x2 pivot doğru toplam; Truncated sonuç tam toplam gibi sunulmaz.
- **Test kimlikleri:** V2-T-F9.02-01, V2-T-F9.02-02.

### V2/F9.03 — Drill-down/Roll-up

- **Dosya sorumluluğu (öneri):** `backend/query_planner/drill.py`
- **Bağımlılık:** V2/F4.02, V2/F7.03 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `DrillRequest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** hierarchy edge ve grain; yeni plan, auth ve L6/L7.
- **Kabul:** Bölge→şehir yeni sorgu; Yetkisiz alt boyut veya local partial total ret.
- **Test kimlikleri:** V2-T-F9.03-01, V2-T-F9.03-02.

### V2/F9.04 — KPI kartları

- **Dosya sorumluluğu (öneri):** `backend/result_engine/kpi.py`
- **Bağımlılık:** V2/F4.10, V2/F3.11 · topolojik dalga 19
- **Veri sözleşmesi / çıktı:** `KPICard` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** metric version, actual value, unit, target reference.
- **Kabul:** Net satış Decimal doğru; Tanımsız hedef uydurulmaz.
- **Test kimlikleri:** V2-T-F9.04-01, V2-T-F9.04-02.

### V2/F9.05 — Zaman serisi karşılaştırması

- **Dosya sorumluluğu (öneri):** `backend/result_engine/time_series.py`
- **Bağımlılık:** V2/F9.04, V2/F4.07 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `TimeSeriesSpec` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** dönem hizalama, timezone, missing≠0.
- **Kabul:** Aylık seri hizalanır; Eksik dönem sıfırla doldurulmaz.
- **Test kimlikleri:** V2-T-F9.05-01, V2-T-F9.05-02.

### V2/F9.06 — Yüzdesel ve dönemsel analiz

- **Dosya sorumluluğu (öneri):** `backend/result_engine/comparison.py`
- **Bağımlılık:** V2/F9.05 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `ComparisonValue` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** (new-old)/old, zero/negative base explicit politika.
- **Kabul:** 100→120 %20; Sıfır payda undefined.
- **Test kimlikleri:** V2-T-F9.06-01, V2-T-F9.06-02.

### V2/F9.07 — CSV/Excel export

- **Dosya sorumluluğu (öneri):** `backend/result_engine/export.py`
- **Bağımlılık:** V2/F8.07, V2/F9.02 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `ExportArtifact` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** izinli satırlar, CSV formula escape, encoding ve metadata.
- **Kabul:** CSV roundtrip ve Excel hücreleri doğru; Yetkisiz/tehlikeli formül aktarılmaz.
- **Test kimlikleri:** V2-T-F9.07-01, V2-T-F9.07-02.

### V2/F9.08 — PDF analitik rapor

- **Dosya sorumluluğu (öneri):** `backend/result_engine/report_export.py`
- **Bağımlılık:** V2/F9.04, V2/F9.07 · topolojik dalga 22
- **Veri sözleşmesi / çıktı:** `ReportArtifact` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** deterministik tablo, font ve lineage; yerel renderer ancak ADR.
- **Kabul:** Sentetik PDF sayıları eşleşir; Kısıtlı veri veya eksik font gizli fallback olmaz.
- **Test kimlikleri:** V2-T-F9.08-01, V2-T-F9.08-02.

### V2/F9.09 — Kaydedilebilir dashboard

- **Dosya sorumluluğu (öneri):** `backend/result_engine/dashboard.py`
- **Bağımlılık:** V2/F9.03, V2/F9.06, V2/F8.07 · topolojik dalga 22
- **Veri sözleşmesi / çıktı:** `DashboardDefinition` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** sürüm, owner, query reference, refresh reauthorization.
- **Kabul:** Kaydedilen dashboard güncellenir; Rol iptali eski sonuç erişimini kapatır.
- **Test kimlikleri:** V2-T-F9.09-01, V2-T-F9.09-02.

### V2/F9.10 — Sonuç veri kökeni

- **Dosya sorumluluğu (öneri):** `backend/result_engine/provenance.py`
- **Bağımlılık:** V2/F4.11, V2/F9.04, V2/F8.08 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `ResultProvenance` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** request/plan/schema/policy/metric hash, truncation ve timestamp.
- **Kabul:** Rapor kaynak izine bağlanır; Gizli kolon/DSN veya yanlış full result iddiası yok.
- **Test kimlikleri:** V2-T-F9.10-01, V2-T-F9.10-02, V2-X-10.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F10 — Scientific Benchmark Intelligence

**Katman:** L9 · **Durum:** PLAN_ONLY · **Kaynak:** S03, S06, S12, S13, S21

**Amaç:** Ölçüm altyapısı erken; gerçek model koşuları sentetik UI entegrasyonu sonrası.

## Bilimsel temel ve tasarım

TSA = sum_i 1[∀ j∈suite_i: result(pred_i,DB_j)=result(gold_i,DB_j)] / N_eligible. Bag multiset, typed NULL, column order, ORDER BY ve LIMIT semantiği; implicit order için açık değerlendirme politikası. Gold ambiguity veya timeout ayrı; hiçbir kayıt sessiz düşmez. Data split DB-level disjoint; train/dev/calibration/holdout ayrı manifest; aynı schema family ve template overlap raporla. V1 ve V2 matched IDs, model SHA ve kaynak kontrolü. RAG leave-one-out tek değişken, sıcak/soğuk ayrı, seed/num threads sabit; birden çok test için Holm: sıralı p_(i) ≤ alpha/(m−i+1). Pareto dominance: EX≥, latency≤, VRAM≤ ve en az bir strict; güvenlik ve lisans hard filter. EX tek başarı metriği değil; coverage, correct-answer rate, semantic risk, latency, peak, calibration ve subgroup CI. D0–D8 tarihsel profiller değişmez; V2 deney adları `V2-B0`, `V2-B1`... ayrı registry, D7 geriye dönük doldurulmaz.

## Görev kartları

### V2/F10.01 — TURSpider tam D8

- **Dosya sorumluluğu (öneri):** `experiments/v2/turspider/`
- **Bağımlılık:** V2/F10.05, V2/F10.06, V2/F11.16 · topolojik dalga 25
- **Veri sözleşmesi / çıktı:** `BenchmarkRun` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** 1.034 beklenen kayıt, exact IDs ve lisans doğrulama; v1/v2 matched run.
- **Kabul:** Tüm uygun kayıtlar ve EX paydası raporda; 50 pilot tam set diye gösterilmez.
- **Test kimlikleri:** V2-T-F10.01-01, V2-T-F10.01-02.

### V2/F10.02 — BIRDTurk tam D8

- **Dosya sorumluluğu (öneri):** `experiments/v2/birdturk/`
- **Bağımlılık:** V2/F10.05, V2/F10.06, V2/F11.16 · topolojik dalga 25
- **Veri sözleşmesi / çıktı:** `BenchmarkRun` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** 1.534 beklenen kayıt; NC eval-only ve kullanım yetkisi doğrula.
- **Kabul:** Tam izinli değerlendirme ve kırılım; Eğitim/ürün commercial eval izinsiz yapılmaz.
- **Test kimlikleri:** V2-T-F10.02-01, V2-T-F10.02-02.

### V2/F10.03 — Bağımsız Enterprise holdout

- **Dosya sorumluluğu (öneri):** `datasets/manifests/enterprise_v2.toml`
- **Bağımlılık:** V2/F0.07 · topolojik dalga 4
- **Veri sözleşmesi / çıktı:** `SplitManifest` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** DB-level bağımsız ayrım, önceden kilitlenmiş hash, farklı şema ve senaryo.
- **Kabul:** Train/dev/holdout DB disjoint; Eval sorusu RAG/threshold ayarına girmez.
- **Test kimlikleri:** V2-T-F10.03-01, V2-T-F10.03-02.

### V2/F10.04 — Test Suite Accuracy

- **Dosya sorumluluğu (öneri):** `benchmarks/test_suite.py`
- **Bağımlılık:** V2/F3.10, V2/F10.03 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `TestSuiteResult` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** çoklu sentetik DB, tüm sonuçlar eşleşirse başarı; gold timeout ayrı.
- **Kabul:** Farklı SQL ama aynı semantik kabul; Tek DB accidental equivalence başarısız.
- **Test kimlikleri:** V2-T-F10.04-01, V2-T-F10.04-02.

### V2/F10.05 — Column Linking denetimi

- **Dosya sorumluluğu (öneri):** `benchmarks/metrics/schema_linking.py`
- **Bağımlılık:** V2/F0.08, V2/F1.10 · topolojik dalga 13
- **Veri sözleşmesi / çıktı:** `LinkingAudit` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** alias, CTE, wildcard ve qualified set; scope ve label coverage; eksik=N/A.
- **Kabul:** Elle etiketli kolonlar P/R/F1 doğru; Boş gold ve bridge table hatalı precision sayılmaz.
- **Test kimlikleri:** V2-T-F10.05-01, V2-T-F10.05-02.

### V2/F10.06 — Eşli istatistik

- **Dosya sorumluluğu (öneri):** `benchmarks/statistics.py`
- **Bağımlılık:** V2/F0.09, V2/F10.03 · topolojik dalga 5
- **Veri sözleşmesi / çıktı:** `StatisticalReport` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** exact McNemar, paired bootstrap seed ve Holm çoklu test düzeltmesi.
- **Kabul:** Known discordant tablo p doğru; ID veya dataset hash farkı karşılaştırmayı engeller.
- **Test kimlikleri:** V2-T-F10.06-01, V2-T-F10.06-02.

### V2/F10.07 — Zorluk kırılımı

- **Dosya sorumluluğu (öneri):** `benchmarks/stratification.py`
- **Bağımlılık:** V2/F10.05 · topolojik dalga 14
- **Veri sözleşmesi / çıktı:** `StratumMetrics` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** sabit zorluk etiketi, n/CI ve intent; macro/micro açık.
- **Kabul:** Kırılım sayıları toplamla uyumlu; Boş strata sıfır başarı diye yazılmaz.
- **Test kimlikleri:** V2-T-F10.07-01, V2-T-F10.07-02.

### V2/F10.08 — Hata sınıflandırması

- **Dosya sorumluluğu (öneri):** `benchmarks/error_taxonomy.py`
- **Bağımlılık:** V2/F10.05, V2/F3.10 · topolojik dalga 20
- **Veri sözleşmesi / çıktı:** `ErrorAnnotation` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** multi-label, primary root cause, gold ambiguity, çift reviewer kappa.
- **Kabul:** 70 eski hata etiketi korunur; Farklı gold anlamı model hatası diye zorlanmaz.
- **Test kimlikleri:** V2-T-F10.08-01, V2-T-F10.08-02.

### V2/F10.09 — Pareto analizi

- **Dosya sorumluluğu (öneri):** `benchmarks/pareto.py`
- **Bağımlılık:** V2/F10.06, V2/F5.10 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `ParetoPoint` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** EX maks, p95/VRAM min; güvenlik hard constraint; n ve CI.
- **Kabul:** Dominated nokta çıkar; Güvensiz veya farklı sample profili kıyaslanmaz.
- **Test kimlikleri:** V2-T-F10.09-01, V2-T-F10.09-02.

### V2/F10.10 — RAG leave-one-out

- **Dosya sorumluluğu (öneri):** `experiments/v2/rag/`
- **Bağımlılık:** V2/F10.03, V2/F4.12, V2/F11.16 · topolojik dalga 25
- **Veri sözleşmesi / çıktı:** `AblationConfig` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** BM25, dense, rules, values, few-shot ayrı toggle; sabit seed ve ID.
- **Kabul:** Tek faktör farkı doğrulanır; Birden fazla değişken aynı anda değişmez.
- **Test kimlikleri:** V2-T-F10.10-01, V2-T-F10.10-02.

### V2/F10.11 — Quantization ablasyonu

- **Dosya sorumluluğu (öneri):** `experiments/v2/quantization/`
- **Bağımlılık:** V2/F5.08, V2/F10.03, V2/F11.16 · topolojik dalga 25
- **Veri sözleşmesi / çıktı:** `QuantizationRun` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** aynı base model, tokenizer ve bağlam; SHA ve peak ayrı; izinli GGUF.
- **Kabul:** Uyumlu Q4/Q5 karşılaştırması; OOM veya farklı model karşılaştırması başarı değil.
- **Test kimlikleri:** V2-T-F10.11-01, V2-T-F10.11-02.

### V2/F10.12 — Otomatik deney raporu

- **Dosya sorumluluğu (öneri):** `benchmarks/report_v2.py`
- **Bağımlılık:** V2/F10.01, V2/F10.02, V2/F10.04, V2/F10.07, V2/F10.08, V2/F10.09, V2/F10.10, V2/F10.11 · topolojik dalga 26
- **Veri sözleşmesi / çıktı:** `EvidenceReport` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** registry→tablo/grafik; ham artifact checksum, exact p, N/A ve limitations.
- **Kabul:** Kaynak metriğe izlenebilir grafik; Eksik veri veya dirty run release kanıtı sayılmaz.
- **Test kimlikleri:** V2-T-F10.12-01, V2-T-F10.12-02, V2-X-12.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.

---

# F11 — Professional UI & Deployment

**Katman:** L0 · **Durum:** PLAN_ONLY · **Kaynak:** S20, S22

**Amaç:** Önce API sözleşmeleri, sonra React çalışma alanı; sentetik E2E, sonrasında gerçek ölçüm.

## Bilimsel temel ve tasarım

UI state machine: IDLE→PLANNING→AWAITING_APPROVAL→EXECUTING→ANSWERED / CLARIFY / REJECTED / ERROR / CANCELLED. Stale async response request ID/revision eşleşmezse yok sayılır. UI karar vermez, server policy authoritative. Role revocation ve logout cache temizliği; ARIA, keyboard navigation, Türkçe locale ve tarih/sayı formatı. Fake fixture label açık; gerçek GPU/DB ölçümü değil. API/Playwright sentetik acceptance, offline wheelhouse ve model checksum, install rollback. Üretim dağıtımında secret ref, TLS kurum içi bağlantı kararı, no telemetry egress. Kullanıcı gerçek benchmark başlatmadan önce final gate ve kaynak lease.

## Görev kartları

### V2/F11.01 — Genel kontrol paneli

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Overview.tsx`
- **Bağımlılık:** V2/F0.06, V2/F5.02, V2/F6.03 · topolojik dalga 7
- **Veri sözleşmesi / çıktı:** `HealthView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** readiness/queue/model/DB statüleri ve ölçüm zamanı.
- **Kabul:** Fake fixture doğru durum; Eksik veri 0/online gösterilmez.
- **Test kimlikleri:** V2-T-F11.01-01, V2-T-F11.01-02.

### V2/F11.02 — Türkçe SQL çalışma alanı

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/QueryWorkspace.tsx`
- **Bağımlılık:** V2/F8.10, V2/F7.05, V2/F9.10 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `QueryWorkspaceState` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** preview→approve→execute, durum makinesi, stale request cancel.
- **Kabul:** Onaylı plan doğru rapor; Ret veya stale plan yürütülmez.
- **Test kimlikleri:** V2-T-F11.02-01, V2-T-F11.02-02.

### V2/F11.03 — Bağlantı yönetimi UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Connections.tsx`
- **Bağımlılık:** V2/F6.02, V2/F6.10 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `ConnectionView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** server registry, yetki, readiness; secret input write-only.
- **Kabul:** Yetkili bağlantılar listelenir; DSN gösterilmez ve unknown ID seçilmez.
- **Test kimlikleri:** V2-T-F11.03-01, V2-T-F11.03-02.

### V2/F11.04 — ER diyagramı

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/SchemaGraph.tsx`
- **Bağımlılık:** V2/F6.09, V2/F1.04 · topolojik dalga 9
- **Veri sözleşmesi / çıktı:** `SchemaGraphView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** qualified nodes, FK edges, cardinality, scoped graph.
- **Kabul:** Kompozit ilişki doğru çizilir; Denied node ve edge görünmez.
- **Test kimlikleri:** V2-T-F11.04-01, V2-T-F11.04-02.

### V2/F11.05 — Schema Explorer

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/SchemaExplorer.tsx`
- **Bağımlılık:** V2/F6.08, V2/F11.04 · topolojik dalga 10
- **Veri sözleşmesi / çıktı:** `SchemaView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** arama, filtre, detay ve snapshot revision.
- **Kabul:** Sütun tipi ve açıklama görünür; Eski scope cache temizlenir.
- **Test kimlikleri:** V2-T-F11.05-01, V2-T-F11.05-02.

### V2/F11.06 — SQL editörü ve plan

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/SqlEditor.tsx`
- **Bağımlılık:** V2/F8.10, V2/F2.12 · topolojik dalga 21
- **Veri sözleşmesi / çıktı:** `SqlEditorState` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** read-only varsayılan; edit yeni aday ve tam L6; explain without analyze.
- **Kabul:** Yetkili edit yeni onay gerektirir; Doğrudan SQL yürütme yok.
- **Test kimlikleri:** V2-T-F11.06-01, V2-T-F11.06-02.

### V2/F11.07 — Kurumsal bilgi tabanı UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Knowledge.tsx`
- **Bağımlılık:** V2/F4.12 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `KnowledgeView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** draft/review/approval/provenance filtreleri.
- **Kabul:** Onaylı belge görüntülenir; Yetkisiz onay ve ham PII yok.
- **Test kimlikleri:** V2-T-F11.07-01, V2-T-F11.07-02.

### V2/F11.08 — KPI ve metrik yönetimi UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Metrics.tsx`
- **Bağımlılık:** V2/F4.09, V2/F4.11 · topolojik dalga 17
- **Veri sözleşmesi / çıktı:** `MetricView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** version, formula tree, grain ve lineage.
- **Kabul:** Versiyon farkı gösterilir; Onaysız metrik etkinleştirilmez.
- **Test kimlikleri:** V2-T-F11.08-01, V2-T-F11.08-02.

### V2/F11.09 — Model/GPU yönetimi UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Runtime.tsx`
- **Bağımlılık:** V2/F5.08, V2/F5.10 · topolojik dalga 8
- **Veri sözleşmesi / çıktı:** `RuntimeView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** profile select, resource telemetry, queue, lease; model swap yetkili.
- **Kabul:** Fake model değişimi state ile görünür; 8 GB'a iki model aynı anda yüklenmez.
- **Test kimlikleri:** V2-T-F11.09-01, V2-T-F11.09-02.

### V2/F11.10 — Güvenlik ve roller UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Security.tsx`
- **Bağımlılık:** V2/F8.03, V2/F8.09 · topolojik dalga 11
- **Veri sözleşmesi / çıktı:** `PolicyView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** rol/kapsam ve paired scenario preview; sunucu policy authoritative.
- **Kabul:** Yetkili admin değişikliği; UI hide tek güvenlik kontrolü olmaz.
- **Test kimlikleri:** V2-T-F11.10-01, V2-T-F11.10-02.

### V2/F11.11 — Benchmark Laboratuvarı UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Benchmark.tsx`
- **Bağımlılık:** V2/F10.03, V2/F10.05, V2/F10.09 · topolojik dalga 14
- **Veri sözleşmesi / çıktı:** `ExperimentView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** offline job config ve synthetic dry-run; real job final gate.
- **Kabul:** Config doğrulanır; Holdout tune veya GPU koşusu erken başlatılmaz.
- **Test kimlikleri:** V2-T-F11.11-01, V2-T-F11.11-02.

### V2/F11.12 — Deney karşılaştırma UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Compare.tsx`
- **Bağımlılık:** V2/F11.11, V2/F10.06 · topolojik dalga 15
- **Veri sözleşmesi / çıktı:** `ComparisonView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** EX denominator, n, CI, latency, provenance; v1 pilot fixture.
- **Kabul:** Aynı sample çizilir; Full/pilot karıştırılmaz.
- **Test kimlikleri:** V2-T-F11.12-01, V2-T-F11.12-02.

### V2/F11.13 — Audit/observability UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Audit.tsx`
- **Bağımlılık:** V2/F8.08, V2/F8.12 · topolojik dalga 22
- **Veri sözleşmesi / çıktı:** `AuditView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** rol bazlı maske, timeline, filters; global metrics admin only.
- **Kabul:** Request timeline görünür; Cross-tenant event veya raw prompt sızıntısı yok.
- **Test kimlikleri:** V2-T-F11.13-01, V2-T-F11.13-02.

### V2/F11.14 — Analitik dashboard UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/Dashboard.tsx`
- **Bağımlılık:** V2/F9.09, V2/F9.07, V2/F9.08 · topolojik dalga 23
- **Veri sözleşmesi / çıktı:** `DashboardView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** KPI, chart, pivot, drill, export, source ve truncation.
- **Kabul:** Deterministik sentetik grafik; Partial sonuç tam toplam gibi görünmez.
- **Test kimlikleri:** V2-T-F11.14-01, V2-T-F11.14-02.

### V2/F11.15 — Sorgu geçmişi UI

- **Dosya sorumluluğu (öneri):** `frontend/src/pages/History.tsx`
- **Bağımlılık:** V2/F7.08, V2/F9.10 · topolojik dalga 23
- **Veri sözleşmesi / çıktı:** `HistoryView` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** server-side scoped history, TTL, clear ve safe reload; persistence ayrı port.
- **Kabul:** Yetkili geçmiş yeniden açılır; Logout/role revoke cache'i siler.
- **Test kimlikleri:** V2-T-F11.15-01, V2-T-F11.15-02.

### V2/F11.16 — Ayarlar ve offline dağıtım

- **Dosya sorumluluğu (öneri):** `deployment/`, `frontend/src/pages/Settings.tsx`
- **Bağımlılık:** V2/F11.01, V2/F11.02, V2/F11.03, V2/F11.04, V2/F11.05, V2/F11.06, V2/F11.07, V2/F11.08, V2/F11.09, V2/F11.10, V2/F11.11, V2/F11.12, V2/F11.13, V2/F11.14, V2/F11.15, V2/F6.11, V2/F6.12 · topolojik dalga 24
- **Veri sözleşmesi / çıktı:** `ReleaseCandidate` (core frozen sözleşme veya yerel DTO; kaynak tipleri doğrulanacak).
- **Algoritma / işleyiş:** yerel wheel/model manifest, network-denied sentetik Playwright/API E2E, rollback ve erişilebilirlik.
- **Kabul:** 30 eski + yeni sentetik senaryo; kurulum offline; Eksik asset, dış ağ çağrısı veya güvenlik gate fail ise release yok.
- **Test kimlikleri:** V2-T-F11.16-01, V2-T-F11.16-02, V2-X-11.

## Agent çalışma talimatı (taslak)

Yalnız bu pakete ait ve bağımlılıkları geçmiş atomik görevi al. Önce AGENTS.md, ilgili ADR, mevcut modül public API, sözleşme ve testleri oku. Yeni dosya veya sözleşme çakışması varsa dur ve Change Request oluştur. Kırmızı test → küçük kod değişikliği → G1–G5 → ilgili yeni gate; gerçek model ve veri koşusu ancak ayrı G9 onayı ile. PR açıklamasında task/test IDs, dosya farkı, rollback, güvenlik/lisans ve kanıt hashleri yer almalı. Şu anda kodlama yetkisi YOK.


# Ek B — Test Registry (tam liste)

| Test ID | Tür / Gate | Beklenen sonuç |
|---|---|---|
| V2-T-F0.01-01 | unit/analysis / G5 | Manifest aynı committe aynı hashleri verir |
| V2-T-F0.01-02 | unit/analysis / G5 | Eksik kaynak veya farklı SHA kabul edilmez |
| V2-T-F0.02-01 | unit/analysis / G5 | Temiz sentetik koşu tekrar üretilebilir |
| V2-T-F0.02-02 | unit/analysis / G5 | dirty=true kabul raporunu engeller |
| V2-T-F0.03-01 | unit/analysis / G5 | Her profil ADR değerlerine birebir uyar |
| V2-T-F0.03-02 | unit/analysis / G5 | Uyumsuz context veya 4 aday üretim profiline alınmaz |
| V2-T-F0.04-01 | unit/analysis / G5 | Dev fake fixture başlar |
| V2-T-F0.04-02 | unit/analysis / G5 | Üretimde fake veya eksik güvenlik ayarı başlangıcı durdurur |
| V2-T-F0.05-01 | security / G4/G7 | Tam sentetik ayar hazır |
| V2-T-F0.05-02 | security / G4/G7 | Eksik ownership ile sorgu ve plan reddedilir |
| V2-T-F0.06-01 | unit/analysis / G5 | Sağlıklı bileşenlerde ready |
| V2-T-F0.06-02 | unit/analysis / G5 | DB veya embedding arızasında degraded/not-ready ve gizli bilgi yok |
| V2-T-F0.07-01 | unit/analysis / G5 | Bilinen sentetik manifest doğrulanır |
| V2-T-F0.07-02 | unit/analysis / G5 | Hash uyuşmazlığı/NC eğitim talebi engellenir |
| V2-T-F0.08-01 | unit/analysis / G5 | Elle hesaplanan 3 kayıt eşleşir |
| V2-T-F0.08-02 | unit/analysis / G5 | Eksik gold ve 0 saldırı yanlış 0 başarısı oluşturmaz |
| V2-T-F0.09-01 | unit/analysis / G5 | p=.0703 için McNemar anlamsız |
| V2-T-F0.09-02 | unit/analysis / G5 | Eşleşmemiş ID/tekrar kayıt raporu durdurur |
| V2-T-F0.10-01 | unit/analysis / G5 | 415/166 tarihsel envanteri ile fark raporu |
| V2-T-F0.10-02 | unit/analysis / G5 | Silinen veya skip edilen güvenlik testi gate'i düşürür |
| V2-T-F1.01-01 | unit/integration / G5/G6 | satış tutarı amount ile eşleşir |
| V2-T-F1.01-02 | unit/integration / G5/G6 | Yasaklı veya aynı adlı yanlış şema sütunu çıkmaz |
| V2-T-F1.02-01 | unit/integration / G5/G6 | Aynı snapshot cache hit |
| V2-T-F1.02-02 | unit/integration / G5/G6 | Açıklama veya kapsam değişince eski vektör kullanılmaz |
| V2-T-F1.03-01 | unit/integration / G5/G6 | ortalama sayısal alana yönelir |
| V2-T-F1.03-02 | unit/integration / G5/G6 | Metin üzerinde anlamsız SUM adayına izin verilmez |
| V2-T-F1.04-01 | unit/integration / G5/G6 | 1:N ve kompozit anahtar doğru |
| V2-T-F1.04-02 | unit/integration / G5/G6 | Tek sütunlu yanlış join ve unknown 1:1 kabul edilmez |
| V2-T-F1.05-01 | unit/integration / G5/G6 | İki terminal köprüyle bağlanır |
| V2-T-F1.05-02 | unit/integration / G5/G6 | Yetkisiz köprü veya disconnected graf netleştirilir |
| V2-T-F1.06-01 | unit/integration / G5/G6 | Bağlantı korunurken ilgisiz tablolar azalır |
| V2-T-F1.06-02 | unit/integration / G5/G6 | Bütçeyi aşan zorunlu closure sessizce kesilmez |
| V2-T-F1.07-01 | unit/integration / G5/G6 | şehir filter, tutar measure |
| V2-T-F1.07-02 | unit/integration / G5/G6 | Belirsiz metrik kesin olarak seçilmez |
| V2-T-F1.08-01 | unit/integration / G5/G6 | TR kadın ifadesi F koduna doğrulanır |
| V2-T-F1.08-02 | unit/integration / G5/G6 | Çakışan kodlar netleştirilir; PII örneklenmez |
| V2-T-F1.09-01 | unit/integration / G5/G6 | Schema diff sonrası cache miss |
| V2-T-F1.09-02 | unit/integration / G5/G6 | Kurumlar arası cache hit oluşmaz |
| V2-T-F1.10-01 | unit/integration / G5/G6 | Gold fixture P/R/F1 elle uyumlu |
| V2-T-F1.10-02 | unit/integration / G5/G6 | Holdout etiketlerine göre ayar seçilmez |
| V2-T-F2.01-01 | unit/integration / G5/G6 | İlk beş bayi için ranking ve limit 5 |
| V2-T-F2.01-02 | unit/integration / G5/G6 | Ölçüt eksikse clarification |
| V2-T-F2.02-01 | unit/integration / G5/G6 | Geçerli ağaç round-trip |
| V2-T-F2.02-02 | unit/integration / G5/G6 | Döngü veya serbest SQL düğümü kabul edilmez |
| V2-T-F2.03-01 | unit/integration / G5/G6 | Ağaç tipleri çıkarılır |
| V2-T-F2.03-02 | unit/integration / G5/G6 | Uyumsuz comparison ve eksik referans reddedilir |
| V2-T-F2.04-01 | unit/integration / G5/G6 | istenen ad ve ilçe döner |
| V2-T-F2.04-02 | unit/integration / G5/G6 | Gereksiz/denied sütun veya uydurulmuş gold alanı eklenmez |
| V2-T-F2.05-01 | unit/integration / G5/G6 | N:1 ve left join semantiği doğru |
| V2-T-F2.05-02 | unit/integration / G5/G6 | Kartezyen/unknown fanout planı otomatik kabul edilmez |
| V2-T-F2.06-01 | unit/integration / G5/G6 | Tarih sınırı doğru |
| V2-T-F2.06-02 | unit/integration / G5/G6 | NULL = NULL veya serbest ifade kabul edilmez |
| V2-T-F2.07-01 | unit/integration / G5/G6 | 1:N satış toplamı beklenen tutar |
| V2-T-F2.07-02 | unit/integration / G5/G6 | Oranların ortalaması veya double-count engellenir |
| V2-T-F2.08-01 | unit/integration / G5/G6 | grup toplamı eşiği HAVING olur |
| V2-T-F2.08-02 | unit/integration / G5/G6 | Satır filtresi yanlış HAVING'e taşınmaz |
| V2-T-F2.09-01 | unit/integration / G5/G6 | EXISTS doğru scope ile çalışır |
| V2-T-F2.09-02 | unit/integration / G5/G6 | Yazma CTE ve belirsiz korelasyon reddedilir |
| V2-T-F2.10-01 | unit/integration / G5/G6 | UNION ALL duplicate korur |
| V2-T-F2.10-02 | unit/integration / G5/G6 | Farklı arity reddedilir |
| V2-T-F2.11-01 | unit/integration / G5/G6 | RANK eşitlikleri korur |
| V2-T-F2.11-02 | unit/integration / G5/G6 | Belirsiz frame/dialect desteklenmiyorsa abstain |
| V2-T-F2.12-01 | unit/integration / G5/G6 | SQLite/PG eş sonuç verir |
| V2-T-F2.12-02 | unit/integration / G5/G6 | Unsupported düğüm veya identifier injection reddedilir |
| V2-T-F3.01-01 | unit/integration / G5/G6 | Alias farklılığı kabul edilir |
| V2-T-F3.01-02 | unit/integration / G5/G6 | Eksik veya yasaklı çıktı sütunu reddedilir |
| V2-T-F3.02-01 | unit/integration / G5/G6 | N:1 doğrulanır |
| V2-T-F3.02-02 | unit/integration / G5/G6 | N:N çift sayım riski işaretlenir |
| V2-T-F3.03-01 | unit/integration / G5/G6 | aynı sınır farklı alias ile kabul |
| V2-T-F3.03-02 | unit/integration / G5/G6 | eksik zorunlu filtre veya ters operator reddedilir |
| V2-T-F3.04-01 | unit/integration / G5/G6 | müşteri sayısı distinct doğru |
| V2-T-F3.04-02 | unit/integration / G5/G6 | JOIN sonrası tekrarlı müşteri sayımı engellenir |
| V2-T-F3.05-01 | unit/integration / G5/G6 | PK belirlediği alan kabul |
| V2-T-F3.05-02 | unit/integration / G5/G6 | Nullable unique veya cross-table varsayımı kabul edilmez |
| V2-T-F3.06-01 | unit/integration / G5/G6 | IS NULL doğru |
| V2-T-F3.06-02 | unit/integration / G5/G6 | NULL içeren NOT IN anlamsal riski raporlanır |
| V2-T-F3.07-01 | unit/integration / G5/G6 | Ön toplama doğru tutar |
| V2-T-F3.07-02 | unit/integration / G5/G6 | İki bağımsız fact join çift sayımı kabul edilmez |
| V2-T-F3.08-01 | unit/integration / G5/G6 | Ay sonu dahil doğru |
| V2-T-F3.08-02 | unit/integration / G5/G6 | DST veya mali dönem belirsizliği sessiz kaydırılmaz |
| V2-T-F3.09-01 | unit/integration / G5/G6 | Alias dönüşümü eş |
| V2-T-F3.09-02 | unit/integration / G5/G6 | Outer join ve NULL dönüşümü bilinmiyorsa eş sayılmaz |
| V2-T-F3.10-01 | unit/integration / G5/G6 | İki farklı sorguyu ayıran fixture bulunur |
| V2-T-F3.10-02 | unit/integration / G5/G6 | Tek DB eşitliği genel eşdeğerlik sayılmaz |
| V2-T-F3.11-01 | unit/integration / G5/G6 | Negatif iadeli net satış doğru bağlamda kabul |
| V2-T-F3.11-02 | unit/integration / G5/G6 | Geçersiz yüzde/birim ve bilinmeyen domain işaretlenir |
| V2-T-F3.12-01 | unit/integration / G5/G6 | Belirsiz KPI netleştirilir |
| V2-T-F3.12-02 | unit/integration / G5/G6 | Güvensiz SQL yeniden denenmez, yanlış kesinlik yok |
| V2-T-F4.01-01 | unit/integration / G5/G6 | Eski ve yeni sürüm ayrı okunur |
| V2-T-F4.01-02 | unit/integration / G5/G6 | Onaysız sürüm isteme girmez |
| V2-T-F4.02-01 | unit/integration / G5/G6 | şehir→bölge hiyerarşisi |
| V2-T-F4.02-02 | unit/integration / G5/G6 | Cycle ve yetkisiz boyut reddedilir |
| V2-T-F4.03-01 | unit/integration / G5/G6 | net ciro eşanlamı bulunur |
| V2-T-F4.03-02 | unit/integration / G5/G6 | Çatışan terim kullanıcıya sorulur |
| V2-T-F4.04-01 | unit/integration / G5/G6 | net satış bağımlılıkları sıralanır |
| V2-T-F4.04-02 | unit/integration / G5/G6 | Döngü reddedilir |
| V2-T-F4.05-01 | unit/integration / G5/G6 | net satış=brüt−iade |
| V2-T-F4.05-02 | unit/integration / G5/G6 | Sıfır payda NULL/explicit hata; eval() yok |
| V2-T-F4.06-01 | unit/integration / G5/G6 | aynı birim toplamı doğru |
| V2-T-F4.06-02 | unit/integration / G5/G6 | Farklı para birimi kur olmadan toplanmaz |
| V2-T-F4.07-01 | unit/integration / G5/G6 | Ocak dışı mali yıl doğru |
| V2-T-F4.07-02 | unit/integration / G5/G6 | Geçersiz tarih veya DST belirsizliği görünür |
| V2-T-F4.08-01 | unit/integration / G5/G6 | Aktif dönem kuralı seçilir |
| V2-T-F4.08-02 | unit/integration / G5/G6 | Çatışan onaylı kurallar abstain |
| V2-T-F4.09-01 | unit/integration / G5/G6 | Yetkili onay sürümü etkinleştirir |
| V2-T-F4.09-02 | unit/integration / G5/G6 | Yetkisiz self-approval veya stale version reddedilir |
| V2-T-F4.10-01 | unit/integration / G5/G6 | Bilinen KPI LLM olmadan aday üretir |
| V2-T-F4.10-02 | unit/integration / G5/G6 | Yanlış grain ve kural versiyonu yürütülmez |
| V2-T-F4.11-01 | unit/integration / G5/G6 | Net satış kaynak zinciri görünür |
| V2-T-F4.11-02 | unit/integration / G5/G6 | Gizli kaynak adı istemciye sızmaz |
| V2-T-F4.12-01 | unit/integration / G5/G6 | Onaylı yeni belge retrieval'a eklenir |
| V2-T-F4.12-02 | unit/integration / G5/G6 | Zararlı/onaysız içerik karantinada |
| V2-T-F5.01-01 | unit/integration / G5/G6 | İki seçili profil yüklenir |
| V2-T-F5.01-02 | unit/integration / G5/G6 | Lisans/hash eksikse aktivasyon yok |
| V2-T-F5.02-01 | unit/integration / G5/G6 | Fast profile XiYan seçer |
| V2-T-F5.02-02 | unit/integration / G5/G6 | Sığmayan model seçilmez |
| V2-T-F5.03-01 | unit/integration / G5/G6 | Kurumsal KPI Hati veya template |
| V2-T-F5.03-02 | unit/integration / G5/G6 | Gold dataset kimliği üretim feature'ı olmaz |
| V2-T-F5.04-01 | unit/integration / G5/G6 | Onarılabilir hata 2. denemede geçer |
| V2-T-F5.04-02 | unit/integration / G5/G6 | SECURITY→REJECTED, retry yok |
| V2-T-F5.05-01 | unit/integration / G5/G6 | 5120 içinde prompt sığar |
| V2-T-F5.05-02 | unit/integration / G5/G6 | Zorunlu kural kesilmez; taşmada abstain |
| V2-T-F5.06-01 | unit/integration / G5/G6 | Token azalır, zorunlu alanlar aynı |
| V2-T-F5.06-02 | unit/integration / G5/G6 | Kural/tenant bilgisi sessiz atılmaz |
| V2-T-F5.07-01 | unit/integration / G5/G6 | Aynı kapsam cache hit |
| V2-T-F5.07-02 | unit/integration / G5/G6 | Başka tenant/rol prefix reuse yok |
| V2-T-F5.08-01 | unit/integration / G5/G6 | Eşzamanlı iki yükleme seri |
| V2-T-F5.08-02 | unit/integration / G5/G6 | OOM/iptal lease sızdırmaz |
| V2-T-F5.09-01 | unit/integration / G5/G6 | Kuyrukta sıra korunur |
| V2-T-F5.09-02 | unit/integration / G5/G6 | Dolu kuyruk 429/503; yanlış tenant erişmez |
| V2-T-F5.10-01 | unit/integration / G5/G6 | Kuyrukta iptal çalışır |
| V2-T-F5.10-02 | unit/integration / G5/G6 | Çalışan noninterruptible model sahte iptal göstermez |
| V2-T-F5.11-01 | unit/integration / G5/G6 | Doğru projection adayını seçer |
| V2-T-F5.11-02 | unit/integration / G5/G6 | Güvensiz aday hiçbir skorla seçilemez |
| V2-T-F5.12-01 | unit/integration / G5/G6 | Kalibrasyon fixture'da hesaplanır |
| V2-T-F5.12-02 | unit/integration / G5/G6 | Holdout fit veya LLM beyanı confidence sayılmaz |
| V2-T-F6.01-01 | unit/integration / G5/G6 | İki DB'ye farklı adapter seçilir |
| V2-T-F6.01-02 | unit/integration / G5/G6 | Bilinmeyen ID varsayılan DB'ye düşmez |
| V2-T-F6.02-01 | unit/integration / G5/G6 | Yetkili bağlantı ekler |
| V2-T-F6.02-02 | unit/integration / G5/G6 | Yetkisiz veya stale mutation reddedilir |
| V2-T-F6.03-01 | unit/integration / G5/G6 | Doğru role hazır |
| V2-T-F6.03-02 | unit/integration / G5/G6 | Yazma yetkili role readiness vermez |
| V2-T-F6.04-01 | unit/integration / G5/G6 | Ref çözülür ve log maskeli |
| V2-T-F6.04-02 | unit/integration / G5/G6 | Literal DSN API/manifest içine yazılmaz |
| V2-T-F6.05-01 | unit/integration / G5/G6 | A→B reuse context sıfırlanır |
| V2-T-F6.05-02 | unit/integration / G5/G6 | Rollback hatası bağlantıyı discard eder |
| V2-T-F6.06-01 | unit/integration / G5/G6 | İki şemada aynı ad ayrılır |
| V2-T-F6.06-02 | unit/integration / G5/G6 | Metadata hatası eski snapshot ile sessiz yürütülmez |
| V2-T-F6.07-01 | unit/integration / G5/G6 | Sütun silme breaking |
| V2-T-F6.07-02 | unit/integration / G5/G6 | Yalnız sıra değişimi kırılma sayılmaz |
| V2-T-F6.08-01 | unit/integration / G5/G6 | Açıklama ve tip görünür |
| V2-T-F6.08-02 | unit/integration / G5/G6 | Denied sütun isimleri görünmez |
| V2-T-F6.09-01 | security / G4/G7 | Analist izinli nesneleri görür |
| V2-T-F6.09-02 | security / G4/G7 | Yasaklı FK endpoint görünmez |
| V2-T-F6.10-01 | security / G4/G7 | A ve B paralel doğru DB |
| V2-T-F6.10-02 | security / G4/G7 | A token B connection/plan reddedilir |
| V2-T-F6.11-01 | unit/integration / G5/G6 | Sentetik CSV düzgün import |
| V2-T-F6.11-02 | unit/integration / G5/G6 | Formula/macro/zip bomb reddedilir; üretim DB'ye yazılmaz |
| V2-T-F6.12-01 | unit/integration / G5/G6 | Her aday için kanıtlı karar |
| V2-T-F6.12-02 | unit/integration / G5/G6 | Onaysız adapter runtime'a eklenmez |
| V2-T-F7.01-01 | unit/integration / G5/G6 | Aynı oturum planı bulunur |
| V2-T-F7.01-02 | unit/integration / G5/G6 | Başka kullanıcı session ID ile erişemez |
| V2-T-F7.02-01 | unit/integration / G5/G6 | Sadece Trabzon'dakiler şehir ekler |
| V2-T-F7.02-02 | unit/integration / G5/G6 | Belirsiz referans netleştirilir |
| V2-T-F7.03-01 | unit/integration / G5/G6 | Tarih değişikliği diğer filtreleri korur |
| V2-T-F7.03-02 | unit/integration / G5/G6 | Stale policy veya schema yeniden onay ister |
| V2-T-F7.04-01 | unit/integration / G5/G6 | Bu bayi doğru referansa bağlanır |
| V2-T-F7.04-02 | unit/integration / G5/G6 | Birden çok bayi varsa soru sorulur |
| V2-T-F7.05-01 | unit/integration / G5/G6 | Eksik ölçüt seçilince plan tamamlanır |
| V2-T-F7.05-02 | unit/integration / G5/G6 | Yetkisiz seçenek veya expired token reddedilir |
| V2-T-F7.06-01 | unit/integration / G5/G6 | İki dönem karşılaştırması doğru |
| V2-T-F7.06-02 | unit/integration / G5/G6 | Döngü veya bütçe aşımı durur |
| V2-T-F7.07-01 | unit/integration / G5/G6 | Yetkili correction kaydı oluşur |
| V2-T-F7.07-02 | unit/integration / G5/G6 | Gold/PII sızıntısı ve başka tenant feedback engellenir |
| V2-T-F7.08-01 | security / G4/G7 | Geçerli revizyon korunur |
| V2-T-F7.08-02 | security / G4/G7 | A/B tenant ve stale role bütün testlerde ret |
| V2-T-F8.01-01 | security / G4/G7 | İki tenant ayrı veri |
| V2-T-F8.01-02 | security / G4/G7 | İstemci tenant override ve cross-tenant cache reddedilir |
| V2-T-F8.02-01 | security / G4/G7 | Yetkili role doğru bağlantı |
| V2-T-F8.02-02 | security / G4/G7 | Ownership map yoksa production ret |
| V2-T-F8.03-01 | security / G4/G7 | İzinli role ve saat kuralı |
| V2-T-F8.03-02 | security / G4/G7 | Eksik attribute veya deny kuralında ret |
| V2-T-F8.04-01 | security / G4/G7 | Meşru soru korunur |
| V2-T-F8.04-02 | security / G4/G7 | Enjeksiyon DB'ye ulaşmaz |
| V2-T-F8.05-01 | security / G4/G7 | Onaylı doküman görünür |
| V2-T-F8.05-02 | security / G4/G7 | Onaysız/kurcalanmış içerik karantinada |
| V2-T-F8.06-01 | security / G4/G7 | İzinli agregasyon geçer |
| V2-T-F8.06-02 | security / G4/G7 | Küçük grup veya yasaklı çıkarım ret |
| V2-T-F8.07-01 | security / G4/G7 | Yetkili CSV export |
| V2-T-F8.07-02 | security / G4/G7 | Rol değişimi sonrası export reddedilir |
| V2-T-F8.08-01 | security / G4/G7 | Zincir doğrulanır |
| V2-T-F8.08-02 | security / G4/G7 | Silme/sıra değiştirme tespit edilir; anahtar yoksa tamper-proof iddiası yok |
| V2-T-F8.09-01 | security / G4/G7 | Yetkili meşru sorgu geçer |
| V2-T-F8.09-02 | security / G4/G7 | Yetkisiz sorgu DB öncesi ret |
| V2-T-F8.10-01 | security / G4/G7 | Aynı onaylı plan yürütülür |
| V2-T-F8.10-02 | security / G4/G7 | Değişmiş SQL, bağlantı, replay ve rol değişimi ret |
| V2-T-F8.11-01 | security / G4/G7 | İzinli bütçede query geçer |
| V2-T-F8.11-02 | security / G4/G7 | Dolu kuyruk/large body/cost budget ret |
| V2-T-F8.12-01 | security / G4/G7 | Tüm fixture geçer |
| V2-T-F8.12-02 | security / G4/G7 | Güvenlik testi silme veya skip CI fail |
| V2-T-F9.01-01 | unit/integration / G5/G6 | Zaman serisi line seçer |
| V2-T-F9.01-02 | unit/integration / G5/G6 | Yüksek cardinality pie seçilmez |
| V2-T-F9.02-01 | unit/integration / G5/G6 | 2x2 pivot doğru toplam |
| V2-T-F9.02-02 | unit/integration / G5/G6 | Truncated sonuç tam toplam gibi sunulmaz |
| V2-T-F9.03-01 | unit/integration / G5/G6 | Bölge→şehir yeni sorgu |
| V2-T-F9.03-02 | unit/integration / G5/G6 | Yetkisiz alt boyut veya local partial total ret |
| V2-T-F9.04-01 | unit/integration / G5/G6 | Net satış Decimal doğru |
| V2-T-F9.04-02 | unit/integration / G5/G6 | Tanımsız hedef uydurulmaz |
| V2-T-F9.05-01 | unit/integration / G5/G6 | Aylık seri hizalanır |
| V2-T-F9.05-02 | unit/integration / G5/G6 | Eksik dönem sıfırla doldurulmaz |
| V2-T-F9.06-01 | unit/integration / G5/G6 | 100→120 %20 |
| V2-T-F9.06-02 | unit/integration / G5/G6 | Sıfır payda undefined |
| V2-T-F9.07-01 | unit/integration / G5/G6 | CSV roundtrip ve Excel hücreleri doğru |
| V2-T-F9.07-02 | unit/integration / G5/G6 | Yetkisiz/tehlikeli formül aktarılmaz |
| V2-T-F9.08-01 | unit/integration / G5/G6 | Sentetik PDF sayıları eşleşir |
| V2-T-F9.08-02 | unit/integration / G5/G6 | Kısıtlı veri veya eksik font gizli fallback olmaz |
| V2-T-F9.09-01 | unit/integration / G5/G6 | Kaydedilen dashboard güncellenir |
| V2-T-F9.09-02 | unit/integration / G5/G6 | Rol iptali eski sonuç erişimini kapatır |
| V2-T-F9.10-01 | unit/integration / G5/G6 | Rapor kaynak izine bağlanır |
| V2-T-F9.10-02 | unit/integration / G5/G6 | Gizli kolon/DSN veya yanlış full result iddiası yok |
| V2-T-F10.01-01 | benchmark / G9 | Tüm uygun kayıtlar ve EX paydası raporda |
| V2-T-F10.01-02 | benchmark / G9 | 50 pilot tam set diye gösterilmez |
| V2-T-F10.02-01 | benchmark / G9 | Tam izinli değerlendirme ve kırılım |
| V2-T-F10.02-02 | benchmark / G9 | Eğitim/ürün commercial eval izinsiz yapılmaz |
| V2-T-F10.03-01 | unit/analysis / G5 | Train/dev/holdout DB disjoint |
| V2-T-F10.03-02 | unit/analysis / G5 | Eval sorusu RAG/threshold ayarına girmez |
| V2-T-F10.04-01 | unit/analysis / G5 | Farklı SQL ama aynı semantik kabul |
| V2-T-F10.04-02 | unit/analysis / G5 | Tek DB accidental equivalence başarısız |
| V2-T-F10.05-01 | unit/analysis / G5 | Elle etiketli kolonlar P/R/F1 doğru |
| V2-T-F10.05-02 | unit/analysis / G5 | Boş gold ve bridge table hatalı precision sayılmaz |
| V2-T-F10.06-01 | unit/analysis / G5 | Known discordant tablo p doğru |
| V2-T-F10.06-02 | unit/analysis / G5 | ID veya dataset hash farkı karşılaştırmayı engeller |
| V2-T-F10.07-01 | unit/analysis / G5 | Kırılım sayıları toplamla uyumlu |
| V2-T-F10.07-02 | unit/analysis / G5 | Boş strata sıfır başarı diye yazılmaz |
| V2-T-F10.08-01 | unit/analysis / G5 | 70 eski hata etiketi korunur |
| V2-T-F10.08-02 | unit/analysis / G5 | Farklı gold anlamı model hatası diye zorlanmaz |
| V2-T-F10.09-01 | unit/analysis / G5 | Dominated nokta çıkar |
| V2-T-F10.09-02 | unit/analysis / G5 | Güvensiz veya farklı sample profili kıyaslanmaz |
| V2-T-F10.10-01 | benchmark / G9 | Tek faktör farkı doğrulanır |
| V2-T-F10.10-02 | benchmark / G9 | Birden fazla değişken aynı anda değişmez |
| V2-T-F10.11-01 | benchmark / G9 | Uyumlu Q4/Q5 karşılaştırması |
| V2-T-F10.11-02 | benchmark / G9 | OOM veya farklı model karşılaştırması başarı değil |
| V2-T-F10.12-01 | unit/analysis / G5 | Kaynak metriğe izlenebilir grafik |
| V2-T-F10.12-02 | unit/analysis / G5 | Eksik veri veya dirty run release kanıtı sayılmaz |
| V2-T-F11.01-01 | frontend / G6/G8 | Fake fixture doğru durum |
| V2-T-F11.01-02 | frontend / G6/G8 | Eksik veri 0/online gösterilmez |
| V2-T-F11.02-01 | frontend / G6/G8 | Onaylı plan doğru rapor |
| V2-T-F11.02-02 | frontend / G6/G8 | Ret veya stale plan yürütülmez |
| V2-T-F11.03-01 | frontend / G6/G8 | Yetkili bağlantılar listelenir |
| V2-T-F11.03-02 | frontend / G6/G8 | DSN gösterilmez ve unknown ID seçilmez |
| V2-T-F11.04-01 | frontend / G6/G8 | Kompozit ilişki doğru çizilir |
| V2-T-F11.04-02 | frontend / G6/G8 | Denied node ve edge görünmez |
| V2-T-F11.05-01 | frontend / G6/G8 | Sütun tipi ve açıklama görünür |
| V2-T-F11.05-02 | frontend / G6/G8 | Eski scope cache temizlenir |
| V2-T-F11.06-01 | frontend / G6/G8 | Yetkili edit yeni onay gerektirir |
| V2-T-F11.06-02 | frontend / G6/G8 | Doğrudan SQL yürütme yok |
| V2-T-F11.07-01 | frontend / G6/G8 | Onaylı belge görüntülenir |
| V2-T-F11.07-02 | frontend / G6/G8 | Yetkisiz onay ve ham PII yok |
| V2-T-F11.08-01 | frontend / G6/G8 | Versiyon farkı gösterilir |
| V2-T-F11.08-02 | frontend / G6/G8 | Onaysız metrik etkinleştirilmez |
| V2-T-F11.09-01 | frontend / G6/G8 | Fake model değişimi state ile görünür |
| V2-T-F11.09-02 | frontend / G6/G8 | 8 GB'a iki model aynı anda yüklenmez |
| V2-T-F11.10-01 | frontend / G6/G8 | Yetkili admin değişikliği |
| V2-T-F11.10-02 | frontend / G6/G8 | UI hide tek güvenlik kontrolü olmaz |
| V2-T-F11.11-01 | frontend / G6/G8 | Config doğrulanır |
| V2-T-F11.11-02 | frontend / G6/G8 | Holdout tune veya GPU koşusu erken başlatılmaz |
| V2-T-F11.12-01 | frontend / G6/G8 | Aynı sample çizilir |
| V2-T-F11.12-02 | frontend / G6/G8 | Full/pilot karıştırılmaz |
| V2-T-F11.13-01 | frontend / G6/G8 | Request timeline görünür |
| V2-T-F11.13-02 | frontend / G6/G8 | Cross-tenant event veya raw prompt sızıntısı yok |
| V2-T-F11.14-01 | frontend / G6/G8 | Deterministik sentetik grafik |
| V2-T-F11.14-02 | frontend / G6/G8 | Partial sonuç tam toplam gibi görünmez |
| V2-T-F11.15-01 | frontend / G6/G8 | Yetkili geçmiş yeniden açılır |
| V2-T-F11.15-02 | frontend / G6/G8 | Logout/role revoke cache'i siler |
| V2-T-F11.16-01 | frontend / G6/G8 | 30 eski + yeni sentetik senaryo; kurulum offline |
| V2-T-F11.16-02 | frontend / G6/G8 | Eksik asset, dış ağ çağrısı veya güvenlik gate fail ise release yok |
| V2-X-01 | cross-system / G7/G8 | eski güvenlik ID seti yeni collection alt kümesi, yeni skip yok |
| V2-X-02 | cross-system / G7/G8 | doğru adapter, A→B ret, audit masked |
| V2-X-03 | cross-system / G7/G8 | expired/replay/stale token DB öncesi ret |
| V2-X-04 | cross-system / G7/G8 | RLS, read-only, mask ve reset; gerçek PG gate ayrı |
| V2-X-05 | cross-system / G7/G8 | destekli SQL iki dialectte eş sonuç, unsupported ret |
| V2-X-06 | cross-system / G7/G8 | coverage ve silent wrong paydaları doğrulanır |
| V2-X-07 | cross-system / G7/G8 | OOM/cancel sonrası lease serbest; gerçek GPU iddiası yok |
| V2-X-08 | cross-system / G7/G8 | LLM çağrısı 0; L6/L7 ve audit aktif |
| V2-X-09 | cross-system / G7/G8 | stale rev ve başka tenant ret; geçmiş temiz |
| V2-X-10 | cross-system / G7/G8 | kısmi toplam uyarısı; export deny |
| V2-X-11 | cross-system / G7/G8 | dış ağ yok, tüm durumlar doğru, offline kurulum ve rollback |
| V2-X-12 | cross-system / G9/G10 | tam kapsam, ham hash, lisans, CI ve gate kanıtı; eksikse HOLD |

# Ek C — Plan doğrulama ve sınırlar

Registry benzersiz ID, 138 görev, 288 test, her görevin en az iki testi, tüm bağımlılıkların varlığı ve DAG acyclic kontrolünden geçti. Bunlar plan dosyası denetimleridir; repository testleri, kaynak kod derleme, GPU, UI ve güvenlik deneyleri çalıştırılmadı. `NOT_IMPLEMENTED` tüm yeni testlerde geçerlidir. Yeni dosya yolları ve API sözleşmeleri öneridir; implementasyondan önce gerçek kaynak ağacı ile doğrulanır. Gerçek veri ve model lisansları ayrı kabul gerekir.
