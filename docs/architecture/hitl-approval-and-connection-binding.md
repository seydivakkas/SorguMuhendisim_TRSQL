# Onaylı yürütme ve bağlantı bağlama (v1 API)

Bu belge `/v1/plan/commit`, `/v1/query/approved` ve `connection_id` çözümleme sözleşmesini
tanımlar. Freeze adayı ADR-0024 (bağlı HITL onayı) ile uyumlu en küçük v1 düzeltmesidir;
`/v2` rotaları bu değişiklikle eklenmedi.

## Değişmezler

1. **Onaylanan SQL birebir yürütülür.** Sunucu, `/v1/plan/commit` sırasında soruyu planlar,
   modelden tek aday üretir, L6 doğrulamasını ve politika dönüşümünü (`LIMIT` vb.) uygular ve
   son SQL'i saklar. `/v1/query/approved` yalnız bu saklanan SQL'i çalıştırır; model çağrılmaz.
2. **İstemci SQL veya kapsam özeti göndermez.** `scope_hash`, sunucuda bağlantı kimliği +
   etkin politika özeti + RBAC ile kapsamlanmış şemadan hesaplanır.
3. **Yürütmeden önce yeniden doğrulama.** Onaylı SQL, güncel kimlikle L6 ve politika
   kontrolünden yeniden geçer. Politika SQL'i değiştirmek zorunda kalırsa plan bayattır,
   L7 çağrılmaz ve yeni plan istenir. Sessiz yeniden yazma yoktur.
4. **Tek kullanımlık belirteç.** Belirteç kullanıcıya, kiracıya, bağlantıya, kapsam özetine ve
   politika özetine bağlıdır; süre sonu, tekrar kullanım ve SQL özet uyuşmazlığı 403 döner.
5. **Ön onay sırasında iş verisi okunmaz.** Çoklu aday oylaması adayları veritabanında
   çalıştırdığından hazırlık her zaman tek aday kullanır.
6. **Bağlantı kimliği gerçek adaptöre eşlenir.** Bilinmeyen veya yapılandırılmamış kimlik 403
   döner; başka veritabanına geri düşülmez.

## Sözleşme

`POST /v1/plan/commit` — gövde (ek alan yasak):

```json
{"question": "Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?", "connection_id": "sales", "session_id": null}
```

Yanıt: `request_id`, `status`; `status == "answered"` ise `token_id`, `sql`, `sql_sha256`,
`scope_hash`, `expires_at`. Netleştirme veya ret durumunda belirteç yoktur, `clarification`
veya `reason` doludur.

`POST /v1/query/approved` — gövde (ek alan yasak):

```json
{"token_id": "...", "connection_id": "sales", "expected_sql_sha256": "<isteğe bağlı 64 hex>"}
```

Yanıt: `PipelineOutcome`. `report.sql`, onaylanan `sql` ile byte düzeyinde aynıdır.

## Yapılandırma

| Değişken | Etki |
|---|---|
| `TRSQL_CONNECTION_ID` | Tek veritabanının hizmet verdiği bağlantı kimliği. Diğer kimlikler 403. |
| `TRSQL_CONNECTIONS` | Birden çok veritabanı: `{"sales": {"dialect": "sqlite", "sqlite_path": "..."}, "dw": {"dialect": "postgres", "dsn_env": "TRSQL_PG_DSN_DW", "schemas": "public"}}`. DSN değeri JSON'a yazılmaz; yalnız değişken adı. Model bir kez yüklenir ve paylaşılır. |
| `TRSQL_REQUIRE_APPROVAL` | `true` ise `/v1/query` kapalıdır (403); her yürütme onaylı plandan geçer. |

`TRSQL_CONNECTION_OWNERS` birden çok kimlik tanımlar ama yalnız tek veritabanı
yapılandırılmışsa ve `TRSQL_CONNECTION_ID` yoksa uygulama başlamaz (`ConfigError`).

## Bilinen sınırlar

- Onay deposu bellek içidir; süreç yeniden başlarsa bekleyen onaylar kaybolur (FC-03 metadata
  store kararı bekleniyor). Plan/onay süreleri için önerilen 10/5 dk değerleri henüz kabul
  edilmedi; varsayılan onay süresi 300 sn'dir.
- Yönetişim ve geri bildirim rotaları yalnız üretim dışı modda bellek içi depoyla bağlanır.
- MCP adaptörü (`TRSQLMCPServer`) bu bağlama kurallarını henüz kullanmıyor.
