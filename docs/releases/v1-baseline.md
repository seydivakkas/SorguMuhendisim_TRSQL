# TRSQL v1.0 Referans Sürümü (`v1-baseline`)

- **Görev Kimliği:** `V2/F0.01`
- **Referans Sürüm:** `v1.0.0` (`pyproject.toml`: `0.2.0` paket sürümü, PR #13 birleşme noktası)
- **Referans Commit SHA:** `bee9cf22fc88983eef8aa53970e873ee8e462136`
- **Doğrulama Tarihi:** `2026-12-01`
- **Durum:** Sabitlenmiş referans tabanı (TRSQL 2.0 geliştirmeleri bu taban üzerinde ölçülür)

## 1. Mimari Karar Kayıtları (ADR Envanteri)

v1.0 referansında toplam **17 ADR** (`ADR-0001` – `ADR-0017`) aktiftir ve TRSQL 2.0 çalışmalarında değişmez temel olarak korunur:

| ADR | Başlık | Durum |
|---|---|---|
| ADR-0001 | Modular Monolith | Kabul edildi |
| ADR-0002 | Offline-first ve on-prem çalışma (KVKK) | Kabul edildi |
| ADR-0003 | Modelden bağımsızlık: `ModelAdapter` | Kabul edildi |
| ADR-0004 | RBAC şemadan önce; model veritabanına erişemez | Kabul edildi |
| ADR-0005 | Güvenlik ihlalleri reddedilir, yeniden denenmez | Kabul edildi |
| ADR-0006 | Sınırlı yeniden deneme bütçesi | Kabul edildi |
| ADR-0007 | SQL güvenliğinde derinlemesine savunma | Kabul edildi |
| ADR-0008 | Sonuç sayıları deterministik; model sayı üretmez | Kabul edildi |
| ADR-0009 | Veri kümesi lisansları; BIRDTurk yalnız değerlendirme | Kabul edildi |
| ADR-0010 | Teknoloji yığını aday; AR-09'da karara bağlandı | Karara bağlandı (ADR-0012–0017) |
| ADR-0011 | Çevrimdışı OIDC / JWT doğrulaması (`PyJWT[crypto]`) | Kabul edildi |
| ADR-0012 | Yerel model seçimi (`Hati-9B` + `XiYanSQL-7B`), nicemleme ve M-Schema | Kabul edildi |
| ADR-0013 | Hibrit şema bağlama (`HybridSchemaLinker` + Steiner FK) | Kabul edildi |
| ADR-0014 | Çoklu RAG (`BM25` + `bge-m3-q8_0` + `ValueLinker` RRF, FAISS'siz) | Kabul edildi |
| ADR-0015 | Türkçe NLP: saf Python morfoloji ayrıştırıcısı (opsiyonel Zemberek kancası) | Kabul edildi |
| ADR-0016 | Adaptif yönlendirme, sınırlı onarım (`max_attempts=3`) ve `grammar_constrained=false` | Kabul edildi |
| ADR-0017 | D7 ince ayar kararı (`uygulanmadı`) ve D8 deterministik KPI şablonları | Kabul edildi |

## 2. Test Envanteri (Referans Ölçümü)

`bee9cf2` tabanı üzerinde sanal ortam (`.venv`) ile çalıştırılan G1–G5 doğrulaması:

- **Toplam toplanan test:** `420`
- **Geçen test:** `415 passed`
- **Koşullu atlanan test:** `5 skipped` (`2` `@pytest.mark.gpu` + `3` `@pytest.mark.postgres`)
- **Güvenlik kapısı (`pytest -m security`):** `166` test ([kimlik listesi](v1-security-test-ids.txt))
- **Modül sınırları (`tools/check_boundaries.py`):** Temiz (`0` ihlal)
- **Tip denetimi (`mypy`):** Temiz (`78` kaynak dosya, `0` hata)
- **Lint & biçim (`ruff check .` / `ruff format --check .`):** Temiz (`203` dosya)

## 3. Çekirdek Dosya SHA-256 Özetleri (Git Nesne Deposu / LF Kanonik)

| Dosya | SHA-256 |
|---|---|
| `AGENTS.md` | `758a6aefb7060cb6599d41c33656c03fc3aa8409c3ac0e3aa7ae2faa6d7224ff` |
| `pyproject.toml` | `3047ecd2faf3afd3b21fa7c7cc38cb81f37fb05a753e18a34378ccb7919d9df0` |
| `backend/boundaries.toml` | `1945b186752cae9856f6bb02ae6e935f5d192faa67b899f9160b1caaf10c1bd0` |
| `backend/core/contracts.py` | `dba0a5fcb3b3a932d6a4032773914583121c8987440803eb2f68c4bd7b0a8691` |
| `backend/core/ports.py` | `b0937f21df2a887e0d0d889cfcc1039c3f737a2ad2a143dfb720177533b8efe9` |
| `backend/core/config.py` | `da18fe38abb1087272c9c742e25f7eed6d1b8d8568242b63af2eaa5c52fb2910` |
| `configs/default.toml` | `5bf5359883a54dc5e5ae70c542d6dee6953182c4f25ba3599dcd54cd7de5fe50` |
| `docs/adr/README.md` | `4cf953615a97f78145babdc3b8e3641b8071a8cfbdc74f784cac11d3b25096fc` |
| `docs/roadmap.md` | `3ae7f4a04f8419c37816da6b1ec6da82d3fa474ed45dcf7f0bb74dfdc9a42c02` |
| `docs/evaluation/evaluation-plan.md` | `3b98e733007e131a2106aeb7593bbee72b7d9da919daf1bcadcf35fce0b5d9d7` |
| `experiments/reports/ablation-summary.md` | `ab1d6b3756a184bffb549c44b848a39e55a75d8c1a806a3aabdc14fb485a4336` |

Makine tarafından doğrulanabilir referans bildirimi [v1-baseline-manifest.json](v1-baseline-manifest.json) dosyasında tutulur ve `tools/baseline_manifest.py` ile doğrulanır.
