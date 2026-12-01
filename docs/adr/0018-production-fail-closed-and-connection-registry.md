# ADR-0018: Üretim Konfigürasyonu Fail-Closed ve Bağlantı Sahipliği Zorunluluğu

- **Durum:** Önerildi
- **Tarih:** 2026-12-01
- **İlgili AR paketi:** TRSQL 2.0 / F0 (`V2/F0.04`, `V2/F0.05`)
- **İlgili ilkeler:** 01, 04, 07

## Bağlam
v1.0 `create_default_app()` başlangıç noktası `connection_owners` haritası geçmiyor ve `check_connection_ownership(None, ...)` geliştirme/test uyumluluğu için sahiplik denetimini atlıyordu (Denetim A01–A02). Bu durum üretim ortamında açık `development` seçimi olmadan sahte model veya eksik sahiplik/politika ile uygulamanın ayağa kalkma riskini doğuruyordu.

## Karar
- `TRSQL_ENV` açıkça `development` veya `test` olarak ayarlanmadıkça varsayılan dağıtım kipi **`DeploymentMode.PRODUCTION`** kabul edilir (`resolve_deployment_mode`).
- Üretim kipinde `StartupCheck` aşağıdaki ön koşulların tamamını doğrulamadan uygulama **hazır sayılmaz** ve başlangıç `ConfigError` ile durdurulur:
  1. `connection_owners` sahiplik haritasının (`TRSQL_CONNECTION_OWNERS`) tanımlı ve boş olmaması,
  2. Rol politikalarının (`security_policies`) yüklü olması,
  3. Kimlik sağlayıcının (üretimde OIDC/JWKS veya açık onaylı token sağlayıcı) yapılandırılması,
  4. Salt okunur veritabanı rolünün (`TRSQL_DB_ROLE` / SQLite RO) doğrulanması,
  5. Sahte model adaptörünün (`adapter="fake"`) kapalı ve `fail_closed_input_guard=true` olması.
- `create_app(..., fail_closed_ownership=True)` veya üretim kipinde `connection_owners=None` durumunda `/v1/plan` ve `/v1/query` istekleri fail-closed olarak `403 Forbidden` ile reddedilir.

## Sonuçlar
**Olumlu:**
- Eksik güvenlik yapılandırmasıyla üretimde sessizce çalışmaya başlama riski kapatılır.
- Geliştirme ve test ortamları `TRSQL_ENV=development` / `TRSQL_ENV=test` ile belirgin şekilde ayrılır.

**Olumsuz / bedeli:**
- `create_default_app()` kullanan v1 geliştirme/test betiklerinin `TRSQL_ENV=test` (veya sahiplik haritası) belirtmesi gerekir.

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| `connection_owners=None` iken tüm ortamlarda izin vermeye devam etmek | Üretimde yanlış konfigürasyonda kiracı/bağlantı izolasyonunu atlar (Denetim A02). |
| Yalnız uyarı logu basmak | Güvenlik kapısı ihlallerinde fail-closed ilkesine aykırıdır. |

## Doğrulama
- `tests/unit/test_v2_f0_04_deployment_mode.py` (`V2-T-F0.04-01`, `V2-T-F0.04-02`)
- `tests/security/test_v2_f0_05_startup_fail_closed.py` (`V2-T-F0.05-01`, `V2-T-F0.05-02`)
