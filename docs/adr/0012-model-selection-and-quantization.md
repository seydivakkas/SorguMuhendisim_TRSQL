# ADR-0012: Yerel Model Seçimi, Nicemleme ve M-Schema Çıkarım Biçimi

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-02, AR-05, AR-09
- **İlgili ilkeler:** 01, 02, 05, 10

## Bağlam
TRSQL tamamen çevrimdışı (ADR-0002), 8 GB VRAM referans donanımında (NVIDIA GeForce RTX 4070 Laptop GPU, Windows WDDM masaüstü rezervi dahil ~6,6–7,8 GB toplam aygıt tepe izi) ve tek süreçte çalışmalıdır. D0–D8 ablasyonu dört aday üzerinde koşturuldu: `Qwen3-4B-Instruct-2507` (`Q5_K_M`), `Arctic-Text2SQL-R1-7B` (`Q5_K_M`), `XiYanSQL-QwenCoder-7B-2504` (`Q5_K_M`) ve `Hati-Glint-SQL-9B-v1` (`Q4_K_M`).

## Karar
- Ana çıkarım motoru olarak **`llama-cpp-python` (GGUF, `flash_attn=true`, `kv_cache_type="q8_0"`)** seçilmiştir; `ModelAdapter` portu (`backend/model_engine`) korunur.
- İki üretim / değerlendirme profili standartlaştırılmıştır:
  1. **Kurumsal ve Karmaşık Türkçe Analitik Profil (yüksek doğruluk):** **`Hati-Glint-SQL-9B-v1` (`Q4_K_M`, `context_length = 5120`)** — `enterprise` değerlendirmesinde D0 `%9.17` → D8 **`%37.50 EX`** (`+28.33 pp`, McNemar `p = 0.0000`).
  2. **Hafif / Hızlı Profil (`p95 < 15 sn`):** **`XiYanSQL-QwenCoder-7B-2504` (`Q5_K_M`, `context_length = 8192`)** — `turspider` (n=50) üzerinde D6 `%78.00 EX` (`p95 = 9.19s`) / D8 `%74.00 EX` (`p95 = 8.66s`), `birdturk` (n=50) üzerinde D8 **`%30.00 EX` (`p95 = 4.29s`)**.
- **İstem şema biçimi:** Ham DDL (D0) karşısında tek başına D1 adımında kurumsal veriyle sıfır-shot farkı nötr veya hafif düşüş göstermiş olsa da (`Hati-9B` `enterprise` `%9.17 → %8.33`), L3 şema bağlama ve L4 örnek/kural bağlamıyla birlikte (`mschema_v1`, yabancı anahtar ve örnek değerlerle) D2–D8 hibrit akışında `M-Schema` zorunlu biçim olarak korunmuştur.

## Sonuçlar
**Olumlu:**
- D8 tam sistemde `Hati-9B` kurumsalda en yüksek doğruluğu (%37.50 EX), `XiYanSQL-7B` ise `turspider` ve `birdturk`'te `p95 < 9 sn` altında yüksek hızı sağlar.
- Ağırlıklar SHA-256 doğrulamalı GGUF olarak çevrimdışı çalışır.

**Olumsuz / bedeli:**
- `Hati-9B` Windows 11 WDDM üzerinde `context_length = 5120` ile çalışmalıdır (`8192` bağlam uzunluğu masaüstü rezervi altında VRAM baskısı yaratır).
- `Arctic-Text2SQL-R1-7B` yüksek `<think>` gecikmesi (`turspider` D1 `p95 = 17.23s`), `Qwen3-4B-Instruct-2507` ise `enterprise` taban doğruluğu (`%8.33` D1) nedeniyle ana adaylıktan çıkarılmıştır.

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| `Qwen3-4B-Instruct-2507` (`Q5_K_M`) | Kurumsal D1 doğruluğu (%8.33 EX) yetersiz (`../../experiments/2026-11-28-d1-qwen3-4b-enterprise/`). |
| `Arctic-Text2SQL-R1-7B` (`Q5_K_M`) | D0/D1 gecikmesi (`p95 = 12.81s–17.23s`) diğer 7B adayın 5–7× üzerinde (`../../experiments/2026-11-28-d1-arctic-7b-turspider/`). |
| ONNX Runtime GenAI | GGUF `q8_0` KV cache + CUDA bellek kontrolü `llama.cpp`'de doğrudan doğrulandı. |

## Doğrulama
- [`2026-11-28-d1-qwen3-4b-enterprise`](../../experiments/2026-11-28-d1-qwen3-4b-enterprise/)
- [`2026-11-28-d1-arctic-7b-turspider`](../../experiments/2026-11-28-d1-arctic-7b-turspider/)
- [`2026-11-30-d8-hati-9b-enterprise`](../../experiments/2026-11-30-d8-hati-9b-enterprise/)
- [`2026-11-30-d8-xiyansql-7b-turspider`](../../experiments/2026-11-30-d8-xiyansql-7b-turspider/)
- [`2026-11-30-d8-xiyansql-7b-birdturk`](../../experiments/2026-11-30-d8-xiyansql-7b-birdturk/)
- [Ana ablasyon raporu](../../experiments/reports/ablation-summary.md)
