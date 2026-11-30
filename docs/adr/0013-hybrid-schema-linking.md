# ADR-0013: Hibrit Şema Bağlama (`HybridSchemaLinker` + `SchemaGraph` Steiner FK)

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-03, AR-09
- **İlgili ilkeler:** 03, 04, 10

## Bağlam
Büyük şemalarda (28 tablolu kurumsal ERP şeması gibi) tüm DDL'i modele vermek bağlam bütçesini tüketir ve halüsinasyonu artırır. Tek başına sözlük eşleştirmesi Türkçe ekli ifadelerde ve farklı tablo/sütun adlandırmalarında eksik tablo bırakabilir; değerlendirme planına göre eksik tablo sonraki katmanlarda telafi edilemez (hedef Table Recall ≥ 0,95).

## Karar
- L3 şema bağlama katmanı olarak **`HybridSchemaLinker`** (`backend/schema_linking`) ve **`SchemaGraph` Steiner FK JOIN yolu onarımı** (`backend/schema_intelligence`) kalıcı olarak seçilmiştir.
- Eşleştirme sinyalleri RBAC ile kapsamlanmış (`auth.scope_schema()` sonucu) şema üzerinde birleştirilir: sözlük + Türkçe kök/morfoloji normalizasyonu + bulanık eşleşme (`fuzzy`) + gömme benzerliği (`bge-m3-q8_0` / yedek `DeterministicHashEmbedder`) + Steiner en kısa PK/FK köprüleme + çift yönlü doğrulama (`bidirectional_linking=true`).

## Sonuçlar
**Olumlu:**
- D2–D8 boyunca **Tablo Recall**: `enterprise` üzerinde **`%98.9–%100.0`**, `turspider` üzerinde **`%96.7`**, `birdturk` üzerinde **`%100.0`** ölçülmüştür (≥ 0,95 hedefini tüm kümelerde aşar).
- Bağlanan tablolar arasındaki köprü (junction/FK) tablolar `SchemaGraph` üzerinden otomatik eklenir; RAG bağlamıyla birleştiğinde D3'te kurumsal EX'i `+25.00 pp` artıran zemini hazırlar.

**Olumsuz / bedeli:**
- Yüksek recall odaklı aday havuzu (`enterprise` bağlamında çoklu tablo adayları) Tablo Precision değerini düşürür (D6 `Hati-9B` `enterprise` precision `0.068`, D8/D6 analizinde T-16 bulgularına göre ana kalan hata `%45.7` ile `şema_projeksiyon` düzeyindedir).

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| Yalnız sözlük eşleştirici (`LexiconSchemaLinker`, D0/D1) | Kurumsal sözlükte olmayan eş anlamlılar, ekler ve ara JOIN tablolarını yakalayamaz. |
| Ayrı büyük harici LLM ile pre-linking | Ek VRAM ve gecikme maliyeti 8 GB bütçesinde kabul edilemez. |

## Doğrulama
- [`2026-11-29-d2-hati-9b-enterprise`](../../experiments/2026-11-29-d2-hati-9b-enterprise/) (Table Recall `%100.0`)
- [`2026-11-29-d2-hati-9b-turspider`](../../experiments/2026-11-29-d2-hati-9b-turspider/) (Table Recall `%96.7`)
- [`2026-11-29-d2-xiyansql-7b-birdturk`](../../experiments/2026-11-29-d2-xiyansql-7b-birdturk/) (Table Recall `%100.0`)
- [`2026-11-30-d8-hati-9b-enterprise`](../../experiments/2026-11-30-d8-hati-9b-enterprise/) (Table Recall `%98.9`)
- [D2–D4 raporu](../../experiments/reports/d2-d4.md)
