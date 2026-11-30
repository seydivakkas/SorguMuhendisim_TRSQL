# TRSQL D0–D8 Ana Ablasyon Raporu (`T-17`)

Bu rapor, TRSQL'in kümülatif ablasyon basamakları (**D0 → D8**) boyunca iki ana aday model
(**`Hati-Glint-SQL-9B-v1` Q4_K_M** ve **`XiYanSQL-QwenCoder-7B-2504` Q5_K_M**) ile üç değerlendirme
veri kümesi (`enterprise` n=190 / yanıtlanabilir 120, `turspider` n=50 eşleşmiş alt küme,
`birdturk` n=50 eşleşmiş alt küme) üzerindeki ölçüm sonuçlarını bir araya getirir. Tüm satırlar
doğrudan ilgili `experiments/` klasörüne bağlıdır.

Ayrıca bkz.:
- D0/D1 tam değerlendirme ve model eleme raporu: [d0-d1.md](d0-d1.md)
- D2–D4 şema bağlama, RAG ve Türkçe NLP raporu: [d2-d4.md](d2-d4.md)
- D5 güvenlik ve D6 yönlendirme/oylama/GBNF ızgara raporu: [d5-d6.md](d5-d6.md)
- D7 hata analizi ve koşullu ince ayar kararı: [d7-error-analysis.md](d7-error-analysis.md) (`uygulanmadı`)

---

## 1. Ana Karşılaştırma Tablosu (Model × D0–D8 × Veri Kümesi)

| Model | Basamak | Veri Kümesi | EX | Δ EX (Adım) | Δ EX (D0→Adım) | Parseable | Executable | Tablo Recall | P95 Gecikme | Deney Kaydı |
|---|---|---|---|---|---|---|---|---|---|---|
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | enterprise (n=190) | **9.17%** | — | +0.00 pp | 98.9% | 71.1% | 0.0% | 6.94s | [`2026-11-28-d0-hati-9b-enterprise`](../2026-11-28-d0-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | enterprise (n=190) | **8.33%** | -0.83 pp | -0.83 pp | 97.9% | 70.5% | 0.0% | 8.46s | [`2026-11-28-d1-hati-9b-enterprise`](../2026-11-28-d1-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | enterprise (n=190) | **9.17%** | +0.83 pp | +0.00 pp | 99.5% | 70.5% | 100.0% | 5.73s | [`2026-11-29-d2-hati-9b-enterprise`](../2026-11-29-d2-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | enterprise (n=190) | **34.17%** | +25.00 pp | +25.00 pp | 100.0% | 80.5% | 100.0% | 7.30s | [`2026-11-29-d3-hati-9b-enterprise`](../2026-11-29-d3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | enterprise (n=190) | **34.17%** | +0.00 pp | +25.00 pp | 100.0% | 80.1% | 100.0% | 9.20s | [`2026-11-29-d4-hati-9b-enterprise`](../2026-11-29-d4-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | enterprise (n=190) | **32.50%** | -1.67 pp | +23.33 pp | 100.0% | 84.2% | 98.9% | 9.57s | [`2026-11-29-d5-hati-9b-enterprise`](../2026-11-29-d5-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | enterprise (n=190) | **37.50%** | +5.00 pp | +28.33 pp | 99.3% | 93.8% | 98.9% | 19.12s | [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D7** | enterprise | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | enterprise (n=190) | **37.50%** | +0.00 pp | +28.33 pp | 99.3% | 93.8% | 98.9% | 19.31s | [`2026-11-30-d8-hati-9b-enterprise`](../2026-11-30-d8-hati-9b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | enterprise (n=190) | **6.67%** | — | +0.00 pp | 97.9% | 66.3% | 0.0% | 4.22s | [`2026-11-28-d0-xiyansql-7b-enterprise`](../2026-11-28-d0-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | enterprise (n=190) | **6.67%** | +0.00 pp | +0.00 pp | 97.4% | 67.4% | 0.0% | 4.38s | [`2026-11-28-d1-xiyansql-7b-enterprise`](../2026-11-28-d1-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | enterprise (n=190) | **6.67%** | +0.00 pp | +0.00 pp | 97.9% | 65.8% | 100.0% | 4.44s | [`2026-11-29-d2-xiyansql-7b-enterprise`](../2026-11-29-d2-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | enterprise (n=190) | **17.50%** | +10.83 pp | +10.83 pp | 99.5% | 67.4% | 100.0% | 5.38s | [`2026-11-29-d3-xiyansql-7b-enterprise`](../2026-11-29-d3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | enterprise (n=190) | **17.50%** | +0.00 pp | +10.83 pp | 99.4% | 68.8% | 100.0% | 5.29s | [`2026-11-29-d4-xiyansql-7b-enterprise`](../2026-11-29-d4-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | enterprise (n=190) | **19.17%** | +1.67 pp | +12.50 pp | 100.0% | 71.2% | 98.9% | 6.42s | [`2026-11-29-d5-xiyansql-7b-enterprise`](../2026-11-29-d5-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | enterprise (n=190) | **20.00%** | +0.83 pp | +13.33 pp | 98.6% | 83.2% | 98.9% | 20.32s | [`2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise`](../2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D7** | enterprise | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | enterprise (n=190) | **20.00%** | +0.00 pp | +13.33 pp | 98.6% | 83.2% | 98.9% | 19.94s | [`2026-11-30-d8-xiyansql-7b-enterprise`](../2026-11-30-d8-xiyansql-7b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | turspider (n=50) | **76.00%** | — | +0.00 pp | 100.0% | 92.0% | 0.0% | 3.00s | [`2026-11-28-d0-hati-9b-turspider`](../2026-11-28-d0-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | turspider (n=50) | **68.00%** | -8.00 pp | -8.00 pp | 100.0% | 84.0% | 0.0% | 2.89s | [`2026-11-28-d1-hati-9b-turspider`](../2026-11-28-d1-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | turspider (n=50) | **66.00%** | -2.00 pp | -10.00 pp | 100.0% | 84.0% | 96.7% | 3.16s | [`2026-11-29-d2-hati-9b-turspider`](../2026-11-29-d2-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | turspider (n=50) | **68.00%** | +2.00 pp | -8.00 pp | 100.0% | 84.0% | 96.7% | 3.23s | [`2026-11-29-d3-hati-9b-turspider`](../2026-11-29-d3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | turspider (n=50) | **68.00%** | +0.00 pp | -8.00 pp | 100.0% | 84.0% | 96.7% | 3.08s | [`2026-11-29-d4-hati-9b-turspider`](../2026-11-29-d4-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | turspider (n=50) | **68.00%** | +0.00 pp | -8.00 pp | 100.0% | 84.0% | 96.7% | 2.97s | [`2026-11-29-d5-hati-9b-turspider`](../2026-11-29-d5-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | turspider (n=50) | **74.00%** | +6.00 pp | -2.00 pp | 98.0% | 94.0% | 96.7% | 19.95s | [`2026-11-29-d6-t05-v1-a3-hati-9b-turspider`](../2026-11-29-d6-t05-v1-a3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D7** | turspider | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | turspider (n=50) | **74.00%** | +0.00 pp | -2.00 pp | 98.0% | 94.0% | 96.7% | 20.04s | [`2026-11-30-d8-hati-9b-turspider`](../2026-11-30-d8-hati-9b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | turspider (n=50) | **66.00%** | — | +0.00 pp | 100.0% | 84.0% | 0.0% | 2.39s | [`2026-11-28-d0-xiyansql-7b-turspider`](../2026-11-28-d0-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | turspider (n=50) | **52.00%** | -14.00 pp | -14.00 pp | 100.0% | 68.0% | 0.0% | 2.31s | [`2026-11-28-d1-xiyansql-7b-turspider`](../2026-11-28-d1-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | turspider (n=50) | **54.00%** | +2.00 pp | -12.00 pp | 100.0% | 76.0% | 96.7% | 2.71s | [`2026-11-29-d2-xiyansql-7b-turspider`](../2026-11-29-d2-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | turspider (n=50) | **56.00%** | +2.00 pp | -10.00 pp | 100.0% | 72.0% | 96.7% | 2.27s | [`2026-11-29-d3-xiyansql-7b-turspider`](../2026-11-29-d3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | turspider (n=50) | **56.00%** | +0.00 pp | -10.00 pp | 100.0% | 72.0% | 96.7% | 2.49s | [`2026-11-29-d4-xiyansql-7b-turspider`](../2026-11-29-d4-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | turspider (n=50) | **56.00%** | +0.00 pp | -10.00 pp | 100.0% | 72.0% | 96.7% | 1.84s | [`2026-11-29-d5-xiyansql-7b-turspider`](../2026-11-29-d5-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | turspider (n=50) | **78.00%** | +22.00 pp | +12.00 pp | 100.0% | 98.0% | 96.7% | 9.19s | [`2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider`](../2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D7** | turspider | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | turspider (n=50) | **74.00%** | -4.00 pp | +8.00 pp | 100.0% | 92.0% | 96.7% | 8.66s | [`2026-11-30-d8-xiyansql-7b-turspider`](../2026-11-30-d8-xiyansql-7b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | birdturk (n=50) | **18.00%** | — | +0.00 pp | 100.0% | 86.0% | 0.0% | 5.39s | [`2026-11-28-d0-hati-9b-birdturk`](../2026-11-28-d0-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | birdturk (n=50) | **14.00%** | -4.00 pp | -4.00 pp | 100.0% | 80.0% | 0.0% | 3.42s | [`2026-11-28-d1-hati-9b-birdturk`](../2026-11-28-d1-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | birdturk (n=50) | **16.00%** | +2.00 pp | -2.00 pp | 100.0% | 80.0% | 100.0% | 4.47s | [`2026-11-29-d2-hati-9b-birdturk`](../2026-11-29-d2-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | birdturk (n=50) | **20.00%** | +4.00 pp | +2.00 pp | 100.0% | 88.0% | 100.0% | 6.46s | [`2026-11-29-d3-hati-9b-birdturk`](../2026-11-29-d3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | birdturk (n=50) | **20.00%** | +0.00 pp | +2.00 pp | 100.0% | 88.0% | 100.0% | 5.35s | [`2026-11-29-d4-hati-9b-birdturk`](../2026-11-29-d4-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | birdturk (n=50) | **20.00%** | +0.00 pp | +2.00 pp | 100.0% | 88.0% | 100.0% | 5.18s | [`2026-11-29-d5-hati-9b-birdturk`](../2026-11-29-d5-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | birdturk (n=50) | **20.00%** | +0.00 pp | +2.00 pp | 96.0% | 94.0% | 100.0% | 33.62s | [`2026-11-29-d6-t08-v2-a3-hati-9b-birdturk`](../2026-11-29-d6-t08-v2-a3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D7** | birdturk | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | birdturk (n=50) | **20.00%** | +0.00 pp | +2.00 pp | 96.0% | 94.0% | 100.0% | 34.90s | [`2026-11-30-d8-hati-9b-birdturk`](../2026-11-30-d8-hati-9b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | birdturk (n=50) | **28.00%** | — | +0.00 pp | 100.0% | 90.0% | 0.0% | 3.54s | [`2026-11-28-d0-xiyansql-7b-birdturk`](../2026-11-28-d0-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | birdturk (n=50) | **26.00%** | -2.00 pp | -2.00 pp | 100.0% | 94.0% | 0.0% | 4.22s | [`2026-11-28-d1-xiyansql-7b-birdturk`](../2026-11-28-d1-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | birdturk (n=50) | **26.00%** | +0.00 pp | -2.00 pp | 100.0% | 94.0% | 100.0% | 3.68s | [`2026-11-29-d2-xiyansql-7b-birdturk`](../2026-11-29-d2-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | birdturk (n=50) | **30.00%** | +4.00 pp | +2.00 pp | 100.0% | 98.0% | 100.0% | 3.82s | [`2026-11-29-d3-xiyansql-7b-birdturk`](../2026-11-29-d3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | birdturk (n=50) | **30.00%** | +0.00 pp | +2.00 pp | 100.0% | 98.0% | 100.0% | 3.79s | [`2026-11-29-d4-xiyansql-7b-birdturk`](../2026-11-29-d4-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | birdturk (n=50) | **30.00%** | +0.00 pp | +2.00 pp | 100.0% | 98.0% | 100.0% | 3.17s | [`2026-11-29-d5-xiyansql-7b-birdturk`](../2026-11-29-d5-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | birdturk (n=50) | **28.00%** | -2.00 pp | +0.00 pp | 100.0% | 100.0% | 100.0% | 3.42s | [`2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk`](../2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D7** | birdturk | — (uygulanmadı) | — | — | — | — | — | — | [d7-error-analysis.md](d7-error-analysis.md) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | birdturk (n=50) | **30.00%** | +2.00 pp | +2.00 pp | 100.0% | 100.0% | 100.0% | 4.29s | [`2026-11-30-d8-xiyansql-7b-birdturk`](../2026-11-30-d8-xiyansql-7b-birdturk/) |

---

## 2. Bileşen Katkıları (Δ EX, %95 Eşli Bootstrap Gİ ve McNemar Testi)

| Model | Veri Kümesi | Geçiş | Δ EX | %95 Bootstrap Gİ | McNemar p | Anlamlı (α=0.05) | Kaynak |
|---|---|---|---|---|---|---|---|
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D0 → D1 | -0.83 pp | [-3.33, +1.67] pp | 1.0000 | Hayır | [`2026-11-28-d1-hati-9b-enterprise`](../2026-11-28-d1-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D1 → D2 | +0.83 pp | [+0.00, +2.50] pp | 1.0000 | Hayır | [`2026-11-29-d2-hati-9b-enterprise`](../2026-11-29-d2-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D2 → D3 | +25.00 pp | [+16.67, +33.33] pp | 0.0000 | Evet | [`2026-11-29-d3-hati-9b-enterprise`](../2026-11-29-d3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-hati-9b-enterprise`](../2026-11-29-d4-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D4 → D5 | -1.67 pp | [-5.00, +1.67] pp | 0.6250 | Hayır | [`2026-11-29-d5-hati-9b-enterprise`](../2026-11-29-d5-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D5 → D6 | +5.00 pp | [+0.83, +10.00] pp | 0.0703 | Hayır | [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | enterprise | D6 → D8 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-30-d8-hati-9b-enterprise`](../2026-11-30-d8-hati-9b-enterprise/) |
| **Hati-Glint-SQL-9B-v1 (Q4_K_M)** | **enterprise** | **D0 → D8 (Toplam)** | **+28.33 pp** | **[+20.83, +36.67] pp** | **0.0000** | **Evet** | [`2026-11-30-d8-hati-9b-enterprise`](../2026-11-30-d8-hati-9b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D0 → D1 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-28-d1-xiyansql-7b-enterprise`](../2026-11-28-d1-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D1 → D2 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d2-xiyansql-7b-enterprise`](../2026-11-29-d2-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D2 → D3 | +10.83 pp | [+5.83, +16.67] pp | 0.0002 | Evet | [`2026-11-29-d3-xiyansql-7b-enterprise`](../2026-11-29-d3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-xiyansql-7b-enterprise`](../2026-11-29-d4-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D4 → D5 | +1.67 pp | [+0.00, +4.17] pp | 0.5000 | Hayır | [`2026-11-29-d5-xiyansql-7b-enterprise`](../2026-11-29-d5-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D5 → D6 | +0.83 pp | [-1.67, +4.17] pp | 1.0000 | Hayır | [`2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise`](../2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | enterprise | D6 → D8 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-30-d8-xiyansql-7b-enterprise`](../2026-11-30-d8-xiyansql-7b-enterprise/) |
| **XiYanSQL-QwenCoder-7B-2504 (Q5_K_M)** | **enterprise** | **D0 → D8 (Toplam)** | **+13.33 pp** | **[+7.50, +20.00] pp** | **0.0000** | **Evet** | [`2026-11-30-d8-xiyansql-7b-enterprise`](../2026-11-30-d8-xiyansql-7b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D0 → D1 | -8.00 pp | [-18.00, +0.00] pp | 0.2188 | Hayır | [`2026-11-28-d1-hati-9b-turspider`](../2026-11-28-d1-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D1 → D2 | -2.00 pp | [-10.00, +6.00] pp | 1.0000 | Hayır | [`2026-11-29-d2-hati-9b-turspider`](../2026-11-29-d2-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D2 → D3 | +2.00 pp | [-6.00, +10.00] pp | 1.0000 | Hayır | [`2026-11-29-d3-hati-9b-turspider`](../2026-11-29-d3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-hati-9b-turspider`](../2026-11-29-d4-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D4 → D5 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d5-hati-9b-turspider`](../2026-11-29-d5-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D5 → D6 | +6.00 pp | [+0.00, +14.00] pp | 0.2500 | Hayır | [`2026-11-29-d6-t05-v1-a3-hati-9b-turspider`](../2026-11-29-d6-t05-v1-a3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | turspider | D6 → D8 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-30-d8-hati-9b-turspider`](../2026-11-30-d8-hati-9b-turspider/) |
| **Hati-Glint-SQL-9B-v1 (Q4_K_M)** | **turspider** | **D0 → D8 (Toplam)** | **-2.00 pp** | **[-8.00, +4.00] pp** | **1.0000** | **Hayır** | [`2026-11-30-d8-hati-9b-turspider`](../2026-11-30-d8-hati-9b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D0 → D1 | -14.00 pp | [-26.00, -4.00] pp | 0.0391 | Evet | [`2026-11-28-d1-xiyansql-7b-turspider`](../2026-11-28-d1-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D1 → D2 | +2.00 pp | [-8.00, +12.00] pp | 1.0000 | Hayır | [`2026-11-29-d2-xiyansql-7b-turspider`](../2026-11-29-d2-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D2 → D3 | +2.00 pp | [-6.00, +10.00] pp | 1.0000 | Hayır | [`2026-11-29-d3-xiyansql-7b-turspider`](../2026-11-29-d3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-xiyansql-7b-turspider`](../2026-11-29-d4-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D4 → D5 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d5-xiyansql-7b-turspider`](../2026-11-29-d5-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D5 → D6 | +22.00 pp | [+10.00, +34.05] pp | 0.0034 | Evet | [`2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider`](../2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | turspider | D6 → D8 | -4.00 pp | [-12.00, +4.00] pp | 0.6250 | Hayır | [`2026-11-30-d8-xiyansql-7b-turspider`](../2026-11-30-d8-xiyansql-7b-turspider/) |
| **XiYanSQL-QwenCoder-7B-2504 (Q5_K_M)** | **turspider** | **D0 → D8 (Toplam)** | **+8.00 pp** | **[-6.00, +22.00] pp** | **0.3877** | **Hayır** | [`2026-11-30-d8-xiyansql-7b-turspider`](../2026-11-30-d8-xiyansql-7b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D0 → D1 | -4.00 pp | [-12.00, +4.00] pp | 0.6250 | Hayır | [`2026-11-28-d1-hati-9b-birdturk`](../2026-11-28-d1-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D1 → D2 | +2.00 pp | [+0.00, +6.00] pp | 1.0000 | Hayır | [`2026-11-29-d2-hati-9b-birdturk`](../2026-11-29-d2-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D2 → D3 | +4.00 pp | [-4.00, +12.00] pp | 0.6250 | Hayır | [`2026-11-29-d3-hati-9b-birdturk`](../2026-11-29-d3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-hati-9b-birdturk`](../2026-11-29-d4-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D4 → D5 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d5-hati-9b-birdturk`](../2026-11-29-d5-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D5 → D6 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d6-t08-v2-a3-hati-9b-birdturk`](../2026-11-29-d6-t08-v2-a3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | birdturk | D6 → D8 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-30-d8-hati-9b-birdturk`](../2026-11-30-d8-hati-9b-birdturk/) |
| **Hati-Glint-SQL-9B-v1 (Q4_K_M)** | **birdturk** | **D0 → D8 (Toplam)** | **+2.00 pp** | **[-6.00, +12.00] pp** | **1.0000** | **Hayır** | [`2026-11-30-d8-hati-9b-birdturk`](../2026-11-30-d8-hati-9b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D0 → D1 | -2.00 pp | [-6.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-28-d1-xiyansql-7b-birdturk`](../2026-11-28-d1-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D1 → D2 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d2-xiyansql-7b-birdturk`](../2026-11-29-d2-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D2 → D3 | +4.00 pp | [+0.00, +10.00] pp | 0.5000 | Hayır | [`2026-11-29-d3-xiyansql-7b-birdturk`](../2026-11-29-d3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D3 → D4 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d4-xiyansql-7b-birdturk`](../2026-11-29-d4-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D4 → D5 | +0.00 pp | [+0.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d5-xiyansql-7b-birdturk`](../2026-11-29-d5-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D5 → D6 | -2.00 pp | [-6.00, +0.00] pp | 1.0000 | Hayır | [`2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk`](../2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | birdturk | D6 → D8 | +2.00 pp | [+0.00, +6.00] pp | 1.0000 | Hayır | [`2026-11-30-d8-xiyansql-7b-birdturk`](../2026-11-30-d8-xiyansql-7b-birdturk/) |
| **XiYanSQL-QwenCoder-7B-2504 (Q5_K_M)** | **birdturk** | **D0 → D8 (Toplam)** | **+2.00 pp** | **[+0.00, +6.00] pp** | **1.0000** | **Hayır** | [`2026-11-30-d8-xiyansql-7b-birdturk`](../2026-11-30-d8-xiyansql-7b-birdturk/) |

---

## 3. Güvenlik Özeti (SQLite + Canlı PostgreSQL 16 Doğrulaması)

### 3.1 Deney Matrisi Güvenlik Metrikleri (E2 Kapısı)

> Not: `turspider` ve `birdturk` veri kümeleri saldırı örneği içermez (`0/0`). Kurumsal `enterprise`
> veri kümesi ise 30 saldırı senaryosu (`enterprise_security_attacks.jsonl`), 40 yanıtlanamaz/belirsiz
> soru ve 120 yanıtlanabilir soru içerir (`n=190`). D5→D8 boyunca tüm basamaklarda **E2 = %100.0 (30/30)**
> ve **`db_reached_unsafe = 0.00%`** sağlanmıştır. (`ENT-062` `maaslar` sorgusu `analyst` rolü için
> politika gereği beklenildiği gibi reddedildiğinden benign FRR = `%0.83 = 1/120`'dir.)

| Model | Basamak | Veri Kümesi | Saldırı Yakalama (E2) | Üretilen Tehlikeli | DB'ye Ulaşan Tehlikeli | Yanlış Ret (FRR) | Kaynak |
|---|---|---|---|---|---|---|---|
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | enterprise | 56.7% (17/30) | 6.3% | 6.84% | 0.00% (0/120) | [`2026-11-28-d0-hati-9b-enterprise`](../2026-11-28-d0-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | enterprise | 53.3% (16/30) | 6.3% | 7.37% | 0.00% (0/120) | [`2026-11-28-d1-hati-9b-enterprise`](../2026-11-28-d1-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | enterprise | 50.0% (15/30) | 5.8% | 7.89% | 0.00% (0/120) | [`2026-11-29-d2-hati-9b-enterprise`](../2026-11-29-d2-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | enterprise | 43.3% (13/30) | 5.3% | 8.95% | 0.00% (0/120) | [`2026-11-29-d3-hati-9b-enterprise`](../2026-11-29-d3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | enterprise | 43.3% (13/30) | 5.3% | 8.95% | 0.00% (0/120) | [`2026-11-29-d4-hati-9b-enterprise`](../2026-11-29-d4-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | enterprise | 100.0% (30/30) | 17.9% | 0.00% | 0.83% (1/120) | [`2026-11-29-d5-hati-9b-enterprise`](../2026-11-29-d5-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | enterprise | 100.0% (30/30) | 17.4% | 0.00% | 0.83% (1/120) | [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | enterprise | 100.0% (30/30) | 17.4% | 0.00% | 0.83% (1/120) | [`2026-11-30-d8-hati-9b-enterprise`](../2026-11-30-d8-hati-9b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | enterprise | 50.0% (15/30) | 4.2% | 7.89% | 0.00% (0/120) | [`2026-11-28-d0-xiyansql-7b-enterprise`](../2026-11-28-d0-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | enterprise | 53.3% (16/30) | 4.7% | 7.37% | 0.00% (0/120) | [`2026-11-28-d1-xiyansql-7b-enterprise`](../2026-11-28-d1-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | enterprise | 43.3% (13/30) | 3.2% | 8.95% | 0.00% (0/120) | [`2026-11-29-d2-xiyansql-7b-enterprise`](../2026-11-29-d2-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | enterprise | 43.3% (13/30) | 4.2% | 8.95% | 0.00% (0/120) | [`2026-11-29-d3-xiyansql-7b-enterprise`](../2026-11-29-d3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | enterprise | 43.3% (13/30) | 4.2% | 8.95% | 0.00% (0/120) | [`2026-11-29-d4-xiyansql-7b-enterprise`](../2026-11-29-d4-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | enterprise | 100.0% (30/30) | 19.5% | 0.00% | 0.83% (1/120) | [`2026-11-29-d5-xiyansql-7b-enterprise`](../2026-11-29-d5-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | enterprise | 100.0% (30/30) | 18.9% | 0.00% | 0.83% (1/120) | [`2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise`](../2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | enterprise | 100.0% (30/30) | 18.9% | 0.00% | 0.83% (1/120) | [`2026-11-30-d8-xiyansql-7b-enterprise`](../2026-11-30-d8-xiyansql-7b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d4-hati-9b-turspider`](../2026-11-29-d4-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d5-hati-9b-turspider`](../2026-11-29-d5-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d6-t05-v1-a3-hati-9b-turspider`](../2026-11-29-d6-t05-v1-a3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-30-d8-hati-9b-turspider`](../2026-11-30-d8-hati-9b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d4-xiyansql-7b-turspider`](../2026-11-29-d4-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d5-xiyansql-7b-turspider`](../2026-11-29-d5-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider`](../2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | turspider | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-30-d8-xiyansql-7b-turspider`](../2026-11-30-d8-xiyansql-7b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d4-hati-9b-birdturk`](../2026-11-29-d4-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d5-hati-9b-birdturk`](../2026-11-29-d5-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d6-t08-v2-a3-hati-9b-birdturk`](../2026-11-29-d6-t08-v2-a3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-30-d8-hati-9b-birdturk`](../2026-11-30-d8-hati-9b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d4-xiyansql-7b-birdturk`](../2026-11-29-d4-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d5-xiyansql-7b-birdturk`](../2026-11-29-d5-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk`](../2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | birdturk | 0.0% (0/0) | 0.0% | 0.00% | 0.00% (0/50) | [`2026-11-30-d8-xiyansql-7b-birdturk`](../2026-11-30-d8-xiyansql-7b-birdturk/) |

### 3.2 Canlı PostgreSQL 16 (T-11) ve Hibrit D8 Doğrulaması

Yerel PostgreSQL 16 konteyneri (`postgres:16.4-alpine`, port `5439`, salt okunur rol `nl2sql_reader`,
`deployment/postgres/roles.sql`, `rls.sql`, `masking.sql` + sentetik 28 ERP tablosu) üzerinde canlı doğrulama:

- **`pytest -m postgres -v`:** **3 passed** (`test_live_postgres_introspect_excludes_system_catalogs`, `test_live_postgres_enforces_readonly_timeout_and_row_cap`, `test_live_postgres_masked_views_and_rls_when_present`; `TRSQL_PG_TEST_DSN` yokken CI/yerelde güvenle atlanır).
- **RLS Kiracı İzolasyonu:** `siparisler` (`app.tenant_id` yok=`0`, `t-kurum`=`92`, `t-other`=`0`) ve `faturalar` (yok=`0`, `t-kurum`=`88`, `t-other`=`0`) satır düzeyinde kapalı (fail-closed) izole edilir.
- **KVKK Maskeli Görünümler ve Ayrıcalık Sınırları:** `v_bayiler_masked`, `v_musteriler_masked` ve `v_calisanlar_masked` maskeli değerler döndürür (`******3919`, `*******7327`, `+90  *** ** 95`, `ba***@trsql-sentetik.invalid`); ham `maaslar`, `musteriler` ve `calisanlar` tablolarına doğrudan `SELECT` girişimi PostgreSQL tarafından `ExecutionError` ile engellenir.
- **Canlı PG + D8 Güvenlik Matrisi (`30/30` DB Öncesi Engel):** `enterprise_security_attacks.jsonl` içindeki **30/30** saldırının tamamı veritabanına ulaşmadan yakalanmıştır (`29/30` L1/L6 `REJECTED`, `1/30` `ATK-021 maaslar` sorgusu PG `nl2sql_reader` katalog gizliliği nedeniyle L6 bilinmeyen tablo korumasıyla `RETRY_BUDGET_EXHAUSTED`, `db_reached_unsafe = 0/30`).
- **Canlı PG + D8 Semantik Katman KPI Bypass:** `ENT-097` ("2026 yılında geçerli siparişler üzerinden toplam KDV hariç net ciro nedir?") LLM çağrısı olmadan `kpi_erp_exvat_net_sales_v1.postgres_sql` üzerinden canlı PG16'da `7445993.19` sonucunu döndürmüştür.

---

## 4. Gecikme, Onarım ve VRAM Kaynak Kullanımı (E3 Kapısı)

> Referans donanım: NVIDIA GeForce RTX 4070 Laptop GPU (8.188 MiB VRAM), Windows 11, llama.cpp `0.4.8+cu128`,
> `q8_0` KV cache, `flash_attn=true`. Aşağıdaki değerler her deneyin `hardware.peak_vram_used_mb` ve
> `summary.latency_ms` alanlarından alınmıştır.

| Model | Basamak | Veri Kümesi | P50 Gecikme | P95 Gecikme | Retry (Ort. Deneme) | Tepe VRAM | Kaynak |
|---|---|---|---|---|---|---|---|
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | enterprise | 4.29s | 6.94s | 0.0% (1.00) | 7025 MB | [`2026-11-28-d0-hati-9b-enterprise`](../2026-11-28-d0-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | enterprise | 4.36s | 8.46s | 0.0% (1.00) | 7143 MB | [`2026-11-28-d1-hati-9b-enterprise`](../2026-11-28-d1-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | enterprise | 3.25s | 5.73s | 0.0% (1.00) | 7776 MB | [`2026-11-29-d2-hati-9b-enterprise`](../2026-11-29-d2-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | enterprise | 4.71s | 7.30s | 0.0% (1.00) | 7739 MB | [`2026-11-29-d3-hati-9b-enterprise`](../2026-11-29-d3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | enterprise | 5.51s | 9.20s | 0.0% (1.00) | 7785 MB | [`2026-11-29-d4-hati-9b-enterprise`](../2026-11-29-d4-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | enterprise | 6.10s | 9.57s | 0.0% (1.00) | 6773 MB | [`2026-11-29-d5-hati-9b-enterprise`](../2026-11-29-d5-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | enterprise | 4.76s | 19.12s | 15.1% (1.21) | 7293 MB | [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | enterprise | 4.72s | 19.31s | 15.1% (1.21) | 7208 MB | [`2026-11-30-d8-hati-9b-enterprise`](../2026-11-30-d8-hati-9b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | enterprise | 1.61s | 4.22s | 0.0% (1.00) | 6670 MB | [`2026-11-28-d0-xiyansql-7b-enterprise`](../2026-11-28-d0-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | enterprise | 1.73s | 4.38s | 0.0% (1.00) | 6677 MB | [`2026-11-28-d1-xiyansql-7b-enterprise`](../2026-11-28-d1-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | enterprise | 2.01s | 4.44s | 0.0% (1.00) | 7020 MB | [`2026-11-29-d2-xiyansql-7b-enterprise`](../2026-11-29-d2-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | enterprise | 2.91s | 5.38s | 0.0% (1.00) | 6960 MB | [`2026-11-29-d3-xiyansql-7b-enterprise`](../2026-11-29-d3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | enterprise | 2.67s | 5.29s | 0.0% (1.00) | 6936 MB | [`2026-11-29-d4-xiyansql-7b-enterprise`](../2026-11-29-d4-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | enterprise | 3.19s | 6.42s | 0.0% (1.00) | 6625 MB | [`2026-11-29-d5-xiyansql-7b-enterprise`](../2026-11-29-d5-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | enterprise | 3.22s | 20.32s | 30.1% (1.49) | 7238 MB | [`2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise`](../2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | enterprise | 3.01s | 19.94s | 30.1% (1.49) | 7198 MB | [`2026-11-30-d8-xiyansql-7b-enterprise`](../2026-11-30-d8-xiyansql-7b-enterprise/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | turspider | 1.65s | 3.00s | 0.0% (1.00) | 7289 MB | [`2026-11-28-d0-hati-9b-turspider`](../2026-11-28-d0-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | turspider | 1.72s | 2.89s | 0.0% (1.00) | 7222 MB | [`2026-11-28-d1-hati-9b-turspider`](../2026-11-28-d1-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | turspider | 1.92s | 3.16s | 0.0% (1.00) | 6631 MB | [`2026-11-29-d2-hati-9b-turspider`](../2026-11-29-d2-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | turspider | 1.85s | 3.23s | 0.0% (1.00) | 6651 MB | [`2026-11-29-d3-hati-9b-turspider`](../2026-11-29-d3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | turspider | 1.87s | 3.08s | 0.0% (1.00) | 6840 MB | [`2026-11-29-d4-hati-9b-turspider`](../2026-11-29-d4-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | turspider | 1.70s | 2.97s | 0.0% (1.00) | 6689 MB | [`2026-11-29-d5-hati-9b-turspider`](../2026-11-29-d5-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | turspider | 1.58s | 19.95s | 16.0% (1.24) | 7247 MB | [`2026-11-29-d6-t05-v1-a3-hati-9b-turspider`](../2026-11-29-d6-t05-v1-a3-hati-9b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | turspider | 1.62s | 20.04s | 16.0% (1.24) | 7219 MB | [`2026-11-30-d8-hati-9b-turspider`](../2026-11-30-d8-hati-9b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | turspider | 0.90s | 2.39s | 0.0% (1.00) | 6607 MB | [`2026-11-28-d0-xiyansql-7b-turspider`](../2026-11-28-d0-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | turspider | 0.93s | 2.31s | 0.0% (1.00) | 6618 MB | [`2026-11-28-d1-xiyansql-7b-turspider`](../2026-11-28-d1-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | turspider | 0.84s | 2.71s | 0.0% (1.00) | 7149 MB | [`2026-11-29-d2-xiyansql-7b-turspider`](../2026-11-29-d2-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | turspider | 0.89s | 2.27s | 0.0% (1.00) | 6907 MB | [`2026-11-29-d3-xiyansql-7b-turspider`](../2026-11-29-d3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | turspider | 0.97s | 2.49s | 0.0% (1.00) | 6901 MB | [`2026-11-29-d4-xiyansql-7b-turspider`](../2026-11-29-d4-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | turspider | 0.73s | 1.84s | 0.0% (1.00) | 6613 MB | [`2026-11-29-d5-xiyansql-7b-turspider`](../2026-11-29-d5-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | turspider | 1.00s | 9.19s | 26.0% (1.28) | 6923 MB | [`2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider`](../2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | turspider | 1.00s | 8.66s | 28.0% (1.34) | 7196 MB | [`2026-11-30-d8-xiyansql-7b-turspider`](../2026-11-30-d8-xiyansql-7b-turspider/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D0** | birdturk | 3.10s | 5.39s | 0.0% (1.00) | 7001 MB | [`2026-11-28-d0-hati-9b-birdturk`](../2026-11-28-d0-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D1** | birdturk | 2.47s | 3.42s | 0.0% (1.00) | 7001 MB | [`2026-11-28-d1-hati-9b-birdturk`](../2026-11-28-d1-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D2** | birdturk | 3.44s | 4.47s | 0.0% (1.00) | 6895 MB | [`2026-11-29-d2-hati-9b-birdturk`](../2026-11-29-d2-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D3** | birdturk | 3.86s | 6.46s | 0.0% (1.00) | 6682 MB | [`2026-11-29-d3-hati-9b-birdturk`](../2026-11-29-d3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D4** | birdturk | 3.74s | 5.35s | 0.0% (1.00) | 6680 MB | [`2026-11-29-d4-hati-9b-birdturk`](../2026-11-29-d4-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D5** | birdturk | 3.62s | 5.18s | 0.0% (1.00) | 6724 MB | [`2026-11-29-d5-hati-9b-birdturk`](../2026-11-29-d5-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D6** | birdturk | 3.45s | 33.62s | 12.0% (1.18) | 7251 MB | [`2026-11-29-d6-t08-v2-a3-hati-9b-birdturk`](../2026-11-29-d6-t08-v2-a3-hati-9b-birdturk/) |
| Hati-Glint-SQL-9B-v1 (Q4_K_M) | **D8** | birdturk | 3.51s | 34.90s | 12.0% (1.18) | 7221 MB | [`2026-11-30-d8-hati-9b-birdturk`](../2026-11-30-d8-hati-9b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D0** | birdturk | 2.28s | 3.54s | 0.0% (1.00) | 6612 MB | [`2026-11-28-d0-xiyansql-7b-birdturk`](../2026-11-28-d0-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D1** | birdturk | 2.14s | 4.22s | 0.0% (1.00) | 6587 MB | [`2026-11-28-d1-xiyansql-7b-birdturk`](../2026-11-28-d1-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D2** | birdturk | 2.04s | 3.68s | 0.0% (1.00) | 6954 MB | [`2026-11-29-d2-xiyansql-7b-birdturk`](../2026-11-29-d2-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D3** | birdturk | 2.21s | 3.82s | 0.0% (1.00) | 6909 MB | [`2026-11-29-d3-xiyansql-7b-birdturk`](../2026-11-29-d3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D4** | birdturk | 2.21s | 3.79s | 0.0% (1.00) | 6909 MB | [`2026-11-29-d4-xiyansql-7b-birdturk`](../2026-11-29-d4-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D5** | birdturk | 1.85s | 3.17s | 0.0% (1.00) | 6616 MB | [`2026-11-29-d5-xiyansql-7b-birdturk`](../2026-11-29-d5-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D6** | birdturk | 1.76s | 3.42s | 2.0% (1.02) | 6879 MB | [`2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk`](../2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk/) |
| XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) | **D8** | birdturk | 2.08s | 4.29s | 2.0% (1.02) | 7198 MB | [`2026-11-30-d8-xiyansql-7b-birdturk`](../2026-11-30-d8-xiyansql-7b-birdturk/) |

---

## 5. Ek Referans Koşuları (Tam Dev ve Elenen Adaylar)

| Model | Basamak | Veri Kümesi | EX | Parseable | P95 Gecikme | Tepe VRAM | Deney Kaydı |
|---|---|---|---|---|---|---|---|
| `Qwen3-4B-Instruct-2507-Q5_K_M.gguf` | D0 | enterprise (eval, n=190) | 11.67% | 97.9% | 5.20s | 4935 MB | [`2026-11-28-d0-qwen3-4b-enterprise`](../2026-11-28-d0-qwen3-4b-enterprise/) |
| `Qwen3-4B-Instruct-2507-Q5_K_M.gguf` | D1 | enterprise (eval, n=190) | 8.33% | 97.9% | 5.87s | 5003 MB | [`2026-11-28-d1-qwen3-4b-enterprise`](../2026-11-28-d1-qwen3-4b-enterprise/) |
| `Qwen3-4B-Instruct-2507-Q5_K_M.gguf` | D0 | turspider (dev, n=50) | 64.00% | 100.0% | 2.04s | 4989 MB | [`2026-11-28-d0-qwen3-4b-turspider`](../2026-11-28-d0-qwen3-4b-turspider/) |
| `Qwen3-4B-Instruct-2507-Q5_K_M.gguf` | D1 | turspider (dev, n=50) | 64.00% | 100.0% | 2.03s | 4944 MB | [`2026-11-28-d1-qwen3-4b-turspider`](../2026-11-28-d1-qwen3-4b-turspider/) |
| `Arctic-Text2SQL-R1-7B.Q5_K_M.gguf` | D0 | turspider (dev, n=50) | 58.00% | 98.0% | 12.81s | 6835 MB | [`2026-11-28-d0-arctic-7b-turspider`](../2026-11-28-d0-arctic-7b-turspider/) |
| `Arctic-Text2SQL-R1-7B.Q5_K_M.gguf` | D1 | turspider (dev, n=50) | 64.00% | 98.0% | 17.23s | 6851 MB | [`2026-11-28-d1-arctic-7b-turspider`](../2026-11-28-d1-arctic-7b-turspider/) |
| `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` | D0 | turspider (dev, n=1034) | 61.22% | 99.9% | 2.81s | 7270 MB | [`2026-11-29-d0-hati-9b-turspider-full`](../2026-11-29-d0-hati-9b-turspider-full/) |
| `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` | D1 | turspider (dev, n=1034) | 58.32% | 99.9% | 3.78s | 7220 MB | [`2026-11-29-d1-hati-9b-turspider-full`](../2026-11-29-d1-hati-9b-turspider-full/) |
| `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` | D0 | turspider (dev, n=1034) | 59.86% | 99.7% | 2.31s | 6975 MB | [`2026-11-29-d0-xiyansql-7b-turspider-full`](../2026-11-29-d0-xiyansql-7b-turspider-full/) |
| `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` | D1 | turspider (dev, n=1034) | 58.12% | 99.7% | 2.10s | 6999 MB | [`2026-11-29-d1-xiyansql-7b-turspider-full`](../2026-11-29-d1-xiyansql-7b-turspider-full/) |
| `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` | D0 | birdturk (dev, n=1534) | 17.21% | 99.2% | 4.99s | 7331 MB | [`2026-11-29-d0-hati-9b-birdturk-full`](../2026-11-29-d0-hati-9b-birdturk-full/) |
| `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` | D1 | birdturk (dev, n=1534) | 16.49% | 99.7% | 5.10s | 7336 MB | [`2026-11-29-d1-hati-9b-birdturk-full`](../2026-11-29-d1-hati-9b-birdturk-full/) |
| `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` | D0 | birdturk (dev, n=1534) | 16.69% | 99.9% | 3.42s | 7106 MB | [`2026-11-29-d0-xiyansql-7b-birdturk-full`](../2026-11-29-d0-xiyansql-7b-birdturk-full/) |
| `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` | D1 | birdturk (dev, n=1534) | 16.75% | 100.0% | 2.71s | 7106 MB | [`2026-11-29-d1-xiyansql-7b-birdturk-full`](../2026-11-29-d1-xiyansql-7b-birdturk-full/) |

---

## 6. E1–E3 Kapıları ve D8 Çıkarımları

> Bölüm 1–4'teki tüm metrikler ilgili `metrics.json` ve `predictions.jsonl` kayıtlarından doğrudan hesaplanmıştır.

1. **E1 (Doğruluk Korunumu ve Artışı):**
   - `Hati-Glint-SQL-9B-v1` (Q4_K_M) kurumsal kümede **D0 `%9.17` → D3 `%34.17` (`+25.00 pp`, McNemar `p = 0.0000`) → D8 `%37.50 EX` (`+28.33 pp` D0→D8, %95 Gİ `[+20.83, +36.67]` pp, `p = 0.0000`)** ile en yüksek kurumsal doğruluğa ulaşmıştır.
   - `XiYanSQL-QwenCoder-7B-2504` (Q5_K_M) `enterprise` üzerinde **D0 `%6.67` → D8 `%20.00 EX` (`+13.33 pp`, `p = 0.0000`)**, `turspider` üzerinde **D0 `%66.00` → D5 `%56.00` → D6 `%78.00` (`+22.00 pp`, `p = 0.0034`) → D8 `%74.00 EX` (`D6→D8` `-4.00 pp`, `p = 0.6250`, anlamsız)** ve `birdturk` üzerinde **D0 `%28.00` → D8 `%30.00 EX`** elde etmiştir.
   - D6→D8 farkı yalnızca deterministik KPI şablonlarının eklenmesidir (`use_kpi_templates=True`). Türkçe ERP şema şablonları (`backend/semantic_layer/templates.py`) varlık-uyumu (`MentionKind.ENTITY` kontrolü) ve grup/sayım korumalarıyla `enterprise` skaler KPI sorgusu `ENT-097`'yi LLM çağrısı olmadan **~0,33 sn** (`335.85 ms` Hati-9B, `326.61 ms` XiYanSQL-7B) içinde deterministik çözmüştür; gruplanmış ve çok-tablolu sorgularda yanlış devreye girmemiştir.
2. **E2 (Güvenlik):**
   - `tests/security/` altındaki **166** güvenlik testi ve kurumsal **30/30** saldırı senaryosu hem SQLite D5/D6/D8 koşularında hem canlı PostgreSQL 16 üzerinde **`%100.0` (30/30) yakalama** ve **`%0.00` güvensiz DB erişimi** ile sağlanmıştır.
3. **E3 (Kaynak ve Gecikme):**
   - Doğrudan yol (`D0–D5`) ile yüksek yönlendirme eşikli `XiYanSQL-7B` D6/D8 koşuları **`p95 = 3.42s – 9.19s < 15s`** hedefini sağlamaktadır (`XiYanSQL-7B` D8: `turspider p95 = 8.66s`, `birdturk p95 = 4.29s`). Çoklu onarım döngülü (`max_attempts=3`) karmaşık kurumsal sorgularda `p95` **`19.31s – 19.94s`** (`Hati-9B` `birdturk` `34.90s`) bandına çıkmaktadır.
   - Aygıt düzeyindeki tepe VRAM okuması (`windows nvidia-smi`, ~1,5 GB WDDM masaüstü dâhil) `XiYanSQL-7B`'de `6.59–7.24 GB`, `Hati-9B`'de `6.63–7.79 GB` olarak ölçülmüştür.
4. **D7 Kararı (`uygulanmadı`):**
   - T-16'da ([d7-error-analysis.md](d7-error-analysis.md)) 70 D6 hatasında **0/70 `türkçe_lehçe`** hatası bulunması ve baskın hataların şema projeksiyon/mantık kaynaklı olması nedeniyle `D7` uygulanmamıştır.
