# TRSQL — Sorgu Mühendisim

**Türkçe doğal dil ile kurumsal veritabanları arasında güvenli, açıklanabilir ve yerel
çalışan bir veri erişim platformu.**

> *Geçen ay Trabzon'daki en çok satış yapan beş bayimiz hangileri?*
> → yetki kontrolü → Türkçe çözümleme → şema eşleştirme → kurumsal kurallar → küçük yerel
> model → 8 aşamalı SQL doğrulama → salt okunur yürütme → tablo, grafik ve Türkçe açıklama

![status](https://img.shields.io/badge/mimari-v1.0%20Modular%20Stack-brightgreen)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-All%20Rights%20Reserved-red?style=flat-square)

TRSQL yalnızca Türkçe metni SQL'e çeviren bir uygulama değildir. Yapay zekâ modeli sistemin
tamamı değil, **değiştirilebilir bir bileşenidir**; yetkilendirme, iş kuralları, sayısal
sonuçlar ve veritabanı erişimi deterministik katmanlarda kalır.

## Öne çıkanlar

- **Turkish Linguistic Intelligence** — ekler, göreli zaman, sayı sözcükleri, belirsizlik tespiti
- **Graph-based Schema Linking** — PK/FK grafı, JOIN yolu keşfi
- **Enterprise RAG & Semantic Intelligence** — onaylı iş kuralları, sürümlü metrikler
- **Hardware-aware Small Language Models** — 3B–9B, 4-bit, 8 GB VRAM
- **Multi-stage SQL Verification** — 8 kontrol, fail-closed, derinlemesine savunma
- **Scientific Benchmark & Evaluation** — D0–D8 ablasyonu, TURSpider / BIRDTurk

## Mimari (L0–L9)

| Katman | Görev | Modüller |
|---|---|---|
| L0 Client | Türkçe sohbet, SQL editörü, grafikler | `frontend/` |
| L1 API & Security Gateway | Kimlik, RBAC, **şemadan önce yetkilendirme** | `api`, `auth` |
| L2 Turkish NLP | Niyet, varlık, yer, zaman, sıralama, limit | `turkish_nlp` |
| L3 Schema Linking | Kelime → tablo/sütun, JOIN yolu | `schema_intelligence`, `schema_linking` |
| L4 Enterprise RAG & Semantic | İş kuralları, metrikler, few-shot | `knowledge_base`, `rag`, `semantic_layer` |
| L5 SQL Generation | Plan, istem, `ModelAdapter`, aday SQL | `query_planner`, `prompt_engine`, `model_engine`, `sql_generator` |
| L6 Verification & Security | Syntax, AST, şema, yetki, maliyet, enjeksiyon… | `sql_validator`, `policy_engine` |
| L7 Execution | Salt okunur, zaman aşımı, satır sınırı | `execution_engine`, `database_adapters` |
| L8 Result Intelligence | Tablo, grafik, deterministik Türkçe açıklama | `result_engine` |
| L9 Evaluation & Observability | Audit, maskeleme, metrikler | `observability`, `benchmarks/` |

Akışı yöneten modül: `orchestration` (bkz. [istek yaşam döngüsü](docs/architecture/request-lifecycle.md)).

**Modular Monolith** ([ADR-0001](docs/adr/0001-modular-monolith.md)): tek süreç, katı modül
sınırları (`backend/boundaries.toml`, CI'da denetlenir).

## Hızlı başlangıç

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev,api]"
pytest                                # tüm testler (GPU/ağ gerekmez)
python tools/check_boundaries.py      # modül sınırları
```

Ayrıntılar: [geliştirme ortamı](docs/guides/getting-started.md).

## Dokümantasyon

| Doküman | İçerik |
|---|---|
| [Mimari genel bakış](docs/architecture/overview.md) | Vizyon, v0.1 değerlendirmesi, L0–L9, teknoloji adayları |
| [İstek yaşam döngüsü](docs/architecture/request-lifecycle.md) | Adımlar, sıra diyagramı, üç hata sınıfı, algoritma |
| [Veri sözleşmeleri](docs/architecture/data-contracts.md) | Pydantic sözleşmeleri ve portlar |
| [Modül haritası](docs/architecture/module-map.md) | Repo yapısı, bağımlılık kuralları |
| [Tasarım ilkeleri](docs/principles.md) | 10 ilke ve nasıl denetlendikleri |
| [ADR'ler](docs/adr/README.md) | Mimari kararlar (0001–0017) |
| [Güvenlik politikası](docs/security/security-policy.md) | Tehdit modeli, katman kontrolleri, KVKK |
| [Değerlendirme planı](docs/evaluation/evaluation-plan.md) | Metrikler, veri kümeleri, D0–D8 ([ana rapor](experiments/reports/ablation-summary.md)) |
| [Yol haritası](docs/roadmap.md) | AR-01–AR-10 ve kod/ölçüm durumu |
| [AGENTS.md](AGENTS.md) | Agent ve geliştirici kuralları |
| [Katkı rehberi](CONTRIBUTING.md) | Dal, commit, PR, ADR süreci |

## Referans donanım

RTX 4070 Laptop (8 GB VRAM, ayrık CUDA bütçesi ≤ 6,8 GB) · 32 GB RAM · Windows 11 / Linux. Bütün model kararları bu donanımda ölçüldü.

## Durum (v1.0.0 — AR-01–AR-10 Tamamlandı)

- **D0–D8 Ablasyonu:** `Hati-Glint-SQL-9B-v1` (Q4_K_M) `enterprise` üzerinde D0 `%9.17` → D8 **`%37.50 EX`** (`+28.33 pp`, McNemar `p = 0.0000`); `XiYanSQL-QwenCoder-7B-2504` (Q5_K_M) `turspider` (n=50) üzerinde D6 **`%78.00`** (`p95 = 9.19s`) / D8 **`%74.00 EX`** (`p95 = 8.66s`), `birdturk` (n=50) üzerinde D8 **`%30.00 EX`** (`p95 = 4.29s`). Ayrıntılar: [ablation-summary.md](experiments/reports/ablation-summary.md).
- **Güvenlik ve Canlı PostgreSQL 16:** `pytest -m security` (**166/166**) ve `enterprise` saldırı setinde **%100.0 (30/30)** DB öncesi engelleme (`db_reached_unsafe = 0.00%`); canlı PostgreSQL 16 üzerinde RLS kiracı izolasyonu, KVKK maskeli görünümler ve salt-okunur `nl2sql_reader` doğrulandı (`pytest -m postgres`: 3/3).
- Ayrıntılı katman durumu (`kodda var` / `gerçek ölçüm`): [yol haritası](docs/roadmap.md#g%C3%BCncel-durum-v100--kod--ger%C3%A7ek-%C3%B6l%C3%A7%C3%BCm-ayr%C4%B1m%C4%B1-e-15).
