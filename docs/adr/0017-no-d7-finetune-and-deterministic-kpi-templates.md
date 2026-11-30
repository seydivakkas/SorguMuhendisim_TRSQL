# ADR-0017: D7 İnce Ayar Kararı (`uygulanmadı`) ve D8 Deterministik KPI Şablonları

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-06, AR-08, AR-09
- **İlgili ilkeler:** 07, 08, 09, 10

## Bağlam
Değerlendirme planı (ADR-0010), D6 sonrası kalan hatalar Türkçe lehçe/sözdizimi kaynaklı sistematik bir boşluk gösteriyorsa PostgreSQL odaklı QLoRA/RAFT ince ayarı (`D7`) yapılmasını, aksi hâlde ince ayar yapılmadan `D8` tam sistemine geçilmesini öngörür. Ek olarak BIRDTurk veri kümesi `cc-by-nc-sa-4.0` lisanslı olduğundan (ADR-0009) ticari/ürün eğitim verisine giremez.

## Karar
- **D7 ince ayarı `uygulanmadı`:** T-16 hata analizinde D6 sonrası 70 başarısız örneğin tamamı etiketlenmiş ve **%0.0 (`0/70`) `türkçe_lehçe`** hatası bulunmuştur. Baskın hatalar `%45.7 (32/70)` şema projeksiyonu ve `%21.4 (15/70)` SQL mantığı/iş kuralı kaynaklıdır; bunlar şema/RAG/şablon mühendisliği sorunudur, model ağırlığı ince ayarı gerektirmez.
- **D8 tam hibrit sistemde deterministik KPI şablonları (`use_kpi_templates = true`):** `backend/semantic_layer/templates.py` içindeki onaylı şablonlar hem `sales/customers/invoices` hem Türkçe kurumsal ERP (`siparisler`, `musteriler`, `faturalar`) için SQLite + PostgreSQL lehçe-duyarlı SQL üretir; `MetricTemplateRegistry.match()` yalnız tekil skaler KPI sorularında tetiklenir (tablo-dışı `MentionKind.ENTITY`, gruplama ve çoklu sayım korumalarıyla) ve her şablon çıktısı yine L6 `SQLValidator` + `PolicyEngine` kapısından geçer.

## Sonuçlar
**Olumlu:**
- D7 ince ayarı yapılmayarak ağırlık bakım maliyeti, sızıntı/lisans riski (`BIRDTurk` NC lisansı; `enterprise_dataset.jsonl` 160/160 `eval` sızıntı önleme ayrımı) ve gereksiz GPU eğitimi önlenmiştir.
- D8'de `ENT-097` KPI sorgusu LLM çağrısı olmadan **~0,33 sn**'de (`Hati-9B` `335.85 ms`, `XiYanSQL-7B` `326.61 ms`) SQLite ve canlı PostgreSQL 16 üzerinde deterministik doğru sonuç vermiş (`E2 = %100.0`, `db_reached_unsafe = 0.00%`); gruplu/çok-tablolu sorular bozulmamıştır.

**Olumsuz / bedeli:**
- D8 karmaşık şema-projeksiyon hatalarını tek başına çözmez (`Hati-9B` `enterprise` `%37.50 EX`); ileride gerçek kurum içi ayrık eğitim kümesi oluşturulursa yalnızca izinli kurumsal veriyle yeni bir ADR altında QLoRA değerlendirilebilir.

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| TURSpider + sentetik veri ile QLoRA D7 ince ayarı | T-16 hata analizi `0/70` dil hatası gösterdi; ek olarak kurumsal veri ayrımı (`eval`-only) ve BIRDTurk NC kısıtı mevcut (ADR-0009). |
| Şablon koruması olmadan geniş anahtar-kelime eşleşmesi | `ENT-098..118` gibi gruplanmış veya çok-tablolu sorguları yanlış tekil skaler KPI ile ezer. |

## Doğrulama
- [D7 hata analizi](../../experiments/reports/d7-error-analysis.md) (`0/70 türkçe_lehçe`)
- [`2026-11-30-d8-hati-9b-enterprise`](../../experiments/2026-11-30-d8-hati-9b-enterprise/) (`%37.50 EX`, `E2 = %100.0`)
- [`2026-11-30-d8-xiyansql-7b-enterprise`](../../experiments/2026-11-30-d8-xiyansql-7b-enterprise/)
- [`2026-11-30-d8-xiyansql-7b-turspider`](../../experiments/2026-11-30-d8-xiyansql-7b-turspider/)
- [`2026-11-30-d8-xiyansql-7b-birdturk`](../../experiments/2026-11-30-d8-xiyansql-7b-birdturk/)
- [Ana ablasyon raporu](../../experiments/reports/ablation-summary.md)
