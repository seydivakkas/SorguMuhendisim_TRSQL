# ADR-0014: Çoklu RAG Bileşimi (`BM25` + `bge-m3-q8_0` + `ValueLinker` + Ağırlıklı RRF)

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-04, AR-09
- **İlgili ilkeler:** 01, 02, 09, 10

## Bağlam
Kurumsal ERP veri kümesinde iş kuralları (`durum <> 'iptal'`, `iade_tutari` düşümü, `Kısıtlı/İngilizce kısaltmalı` `cust_loyalty` / `wh_stock_snap` sütunları) ham şema adlarından tek başına çıkarılamaz. Ayrıca çözümleme tamamen çevrimdışı kalmalı ve 8 GB VRAM bütçesini zorlamamalıdır.

## Karar
- L4 getirici olarak **`HybridKnowledgeRetriever`** (`backend/rag`) kalıcı olarak benimsenmiştir:
  - **Sözcüksel arama:** `BM25Retriever`
  - **Yoğun anlamsal arama:** `DenseRetriever` (`LlamaCppEmbeddingAdapter`, `bge-m3-q8_0.gguf`, SHA-256 doğrulamalı yerel GGUF; ortam değişkeni yoksa deterministik `DeterministicHashEmbedder` yedeği)
  - **Değer bağlantısı (`rag` ekstrası kararı):** Yerleşik MinHash-LSH + Levenshtein tabanlı **`ValueLinker`** (`enable_value_linking`) ve bellek içi vektör taraması korunur; **FAISS (`faiss-cpu`) zorunlu bağımlılık olarak eklenmez**, mevcut bilgi tabanı ölçeğinde ek C++/wheel bağımlılığı gerektirmez.
  - **Birleştirme:** Ağırlıklı Reciprocal Rank Fusion (RRF) ile onaylı iş kuralları, metrik tanımları, sütun açıklamaları ve dinamik few-shot örnekleri (eval sorularından izole eğitim bölümü) L5 istemine eklenir.

## Sonuçlar
**Olumlu:**
- Ablasyon boyunca en büyük tek basamak sıçramasını **D2 → D3** sağlamıştır:
  - `Hati-9B` `enterprise`: `%9.17 → %34.17 EX` (**`+25.00 pp`**, %95 Gİ `[+16.67, +33.33]` pp, McNemar **`p = 0.0000`**).
  - `XiYanSQL-7B` `enterprise`: `%6.67 → %17.50 EX` (**`+10.83 pp`**, %95 Gİ `[+5.83, +16.67]` pp, McNemar **`p = 0.0002`**).
  - `birdturk`: her iki modelde **`+4.00 pp`** (`Hati-9B` `%16 → %20`, `XiYanSQL-7B` `%26 → %30`).
- `bge-m3-q8_0` yüklemesi ana 7B/9B GGUF ile birlikte 8 GB GPU'da güvenle çalışır; harici FAISS ikili bağımlılığı gerekmez.

**Olumsuz / bedeli:**
- `ValueLinker` örnek değer örneklemesi ve ilk indeksleme kurulumda kısa bir sabit ön yükleme süresi ekler.
- On binlerce satırlık dev bir bilgi tabanına geçilirse gelecekte `DenseRetriever` arkasına opsiyonel FAISS/HNSW indeksi port bozulmadan takılabilir.

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| RAG olmadan yalnızca M-Schema + Linking (D2) | Kurumsal EX `%9.17`'de kalır; iş kuralı/kod değeri halüsinasyonu yüksektir (`../../experiments/2026-11-29-d2-hati-9b-enterprise/`). |
| Zorunlu `faiss-cpu` bağımlılığı | Mevcut kural/örnek/değer ölçeğinde yerleşik `DenseRetriever` + `ValueLinker` eşdeğer doğruluk verir ve Windows/offline kurulum karmaşıklığını azaltır. |

## Doğrulama
- [`2026-11-29-d3-hati-9b-enterprise`](../../experiments/2026-11-29-d3-hati-9b-enterprise/)
- [`2026-11-29-d3-xiyansql-7b-enterprise`](../../experiments/2026-11-29-d3-xiyansql-7b-enterprise/)
- [`2026-11-29-d3-xiyansql-7b-birdturk`](../../experiments/2026-11-29-d3-xiyansql-7b-birdturk/)
- [D2–D4 raporu](../../experiments/reports/d2-d4.md)
