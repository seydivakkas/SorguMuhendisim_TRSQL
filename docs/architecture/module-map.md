# Modül Haritası ve Bağımlılık Kuralları

Kaynak: `backend/boundaries.toml` (CI'da `tools/check_boundaries.py` ile denetlenir).

## Repository yapısı

```
SorguMuhendisim_TRSQL/
├── backend/                  # Modular monolith (Python)
│   ├── api/                  # L1  FastAPI uç noktaları (app.py, connections.py, governance.py, feedback.py, studio_v2.py, mcp_server.py)
│   ├── core/                 # —   Sözleşmeler (contracts.py, studio_contracts.py), portlar, hatalar, ayarlar (paylaşılan çekirdek)
│   ├── auth/                 # L1  Kimlik doğrulama, OIDC, RBAC, şema kapsamlama, yetenek çözünürlüğü (capabilities.py)
│   ├── orchestration/        # —   Yaşam döngüsü, yeniden deneme bütçesi, bağlama (wiring), plan_store.py ve studio_*.py servisleri
│   ├── turkish_nlp/          # L2  Türkçe çözümleme
│   ├── schema_intelligence/  # L3  Schema Graph, JOIN yolu
│   ├── schema_linking/       # L3  Kelime → tablo/sütun eşleştirme
│   ├── knowledge_base/       # L4  Kurumsal kurallar, metrikler, örnekler
│   ├── rag/                  # L4  Bilgi getirme, dinamik few-shot
│   ├── semantic_layer/       # L4  Onaylı metrik tanımları
│   ├── query_planner/        # L5  Sorgu planı
│   ├── prompt_engine/        # L5  Sürümlü istem şablonları
│   ├── model_engine/         # L5  ModelAdapter uygulamaları (yerel LLM)
│   ├── sql_generator/        # L5  Model çıktısından SQL adayı
│   ├── sql_validator/        # L6  8 aşamalı doğrulama
│   ├── policy_engine/        # L6  ApprovedQuery üretimi (LIMIT, timeout) + PDF/CSV politika denetimi
│   ├── execution_engine/     # L7  Tek veritabanı kapısı
│   ├── database_adapters/    # L7  SQLite / PostgreSQL sürücüleri
│   ├── result_engine/        # L8  Tablo, grafik, dashboard ve Türkçe açıklama
│   └── observability/        # L9  Audit, maskeleme, metrikler
├── frontend/                 # L0  React 18 + TypeScript + Vite Studio V2 (16 rotalı StudioShell)
│   └── src/                  #     shell · router · state · api · features · pages · components · __tests__/e2e
├── models/                   # Model kartları ve indirme betikleri (ağırlıklar git'e girmez)
├── datasets/                 # Veri kümesi kartları ve lisanslar (ham veri git'e girmez)
├── benchmarks/               # Değerlendirme koşucuları ve metrik tanımları
├── experiments/              # D0–D8 deney konfigürasyonları ve sonuç özetleri
├── synthetic_data/           # Sentetik kurumsal veri üretimi
├── security_policies/        # Rol / tablo / sütun politikaları (örnekler)
├── tests/                    # unit · security · integration · e2e · architecture · postgres · gpu
├── configs/                  # Çalışma zamanı ayarları (gizli bilgi içermez)
├── research/                 # Literatür notları, AR paketi raporları
├── docs/                     # Mimari, ADR, güvenlik, değerlendirme, rehberler
├── deployment/               # On-prem dağıtım (Docker Compose, PG SQL, Nginx, kurulum betikleri)
└── tools/                    # Geliştirici araçları (sınır denetleyici vb.)
```

> **Studio V2 Notu:** Yeni `/v2/*` uçları, yetenek kapıları, plan deposu ve 10 yönetişim/operasyon servisi (`studio_*.py`) mevcut modüler monolit sınırları içinde (`api`, `auth`, `core`, `orchestration`) yer alır; `backend/boundaries.toml` tablosuna yeni üst düzey modül veya çapraz izin eklenmemiştir.

## İzin verilen iç bağımlılıklar

`core` her modül için her zaman serbesttir ve kendisi hiçbir modülü içe aktaramaz.

| Modül | İçe aktarabileceği modüller |
|---|---|
| `api` | `auth`, `orchestration`, `observability` |
| `orchestration` | tüm iş modülleri (tek birleştirici) |
| `schema_linking` | `schema_intelligence` |
| `rag`, `semantic_layer` | `knowledge_base` |
| diğer tüm modüller | yalnız `core` |

```mermaid
flowchart LR
    api --> auth & orchestration & observability
    orchestration --> auth & turkish_nlp & schema_intelligence & schema_linking & knowledge_base & rag & semantic_layer & query_planner & prompt_engine & model_engine & sql_generator & sql_validator & policy_engine & execution_engine & database_adapters & result_engine & observability
    schema_linking --> schema_intelligence
    rag --> knowledge_base
    semantic_layer --> knowledge_base
    sql_generator -. "port: ModelAdapter" .-> model_engine
    execution_engine -. "port: DatabaseAdapter" .-> database_adapters
    model_engine x--x database_adapters
```

## Dış paket kısıtları

| Paket | Yalnızca |
|---|---|
| `sqlite3`, `psycopg`, `asyncpg`, `sqlalchemy` | `database_adapters` |
| `fastapi`, `starlette`, `uvicorn` | `api` |
| `llama_cpp`, `onnxruntime`, `torch`, `transformers` | `model_engine` |
| `sqlglot` | `sql_validator`, `policy_engine` |
| `jwt`, `cryptography` | `auth` (çevrimdışı OIDC / yerel JWKS doğrulama, ADR-0011) |
| `requests`, `httpx`, `urllib3` | hiçbiri (offline-first) |

## Genel API kuralı

Modüller arası içe aktarma, modülün `__init__.py` üzerinden açtığı **genel API**'yi
hedeflemelidir:

```python
from backend.rag import KeywordRetriever  # ✅
from backend.rag.retriever import KeywordRetriever  # ❌ (başka modülden)
```

Bir modülü bağımsız servise ayırmak istendiğinde değişecek tek yer genel API'dir.
