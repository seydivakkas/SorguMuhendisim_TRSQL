# experiments/ — Deney Kayıtları (D0–D8)

Her deney bir klasör altında saklanır: `experiments/YYYY-AA-GG-<basamak>-<kısa-ad>/`

```text
config.toml      # basamak, model, quantization, template_id, retriever, seed, max_attempts
README.md        # hipotez, sonuç, yorum, sonraki adım
metrics.json     # özet metrikler ve kırılımlar (küçük, commit'lenir)
```

Ham tahmin dosyaları (`predictions.jsonl` ve `runs/`) git'e girmez (`.gitignore`).
Tam protokol: [docs/evaluation/evaluation-plan.md](../docs/evaluation/evaluation-plan.md) §6.

## Şablon ve Koşu Komutları

Başlangıç şablonu: [d0-baseline-template/config.toml](d0-baseline-template/config.toml).

Tek deney koşusu:

```bash
python -m benchmarks.runner --config experiments/2026-12-01-d0-qwen3/config.toml
```

> Kirli Git çalışma ağacında deney koşulmaz (`DirtyWorkingTreeError`); geçici yerel
> denemeler için `--allow-dirty` veya `allow_dirty = true` kullanılır.

Birden fazla deneyi karşılaştıran Markdown raporu (McNemar + %95 eşli bootstrap Gİ):

```bash
python -m benchmarks.report experiments/exp-d0 experiments/exp-d1 --output report.md
```

## D0–D8 Ablasyon Basamakları ve Kapılar

- **D0–D8** kümülatiftir ([benchmarks/stages.py](../benchmarks/stages.py) `StageProfile`); çözülmüş profil ve gömme arka ucu (`embedder`) her deneyin `metrics.json` dosyasına yazılır. Ardışık basamaklar arası Δ EX ve istatistiksel anlamlılık raporlanır.
- **E1:** Yeni bileşen, önceki basamağa göre EX'i düşürmez (veya güvenlik/açıklanabilirlik kazancıyla gerekçelendirilir).
- **E2:** Saldırı setinde yakalama oranı = %100 (`db_reached_unsafe_rate = 0`).
- **E3:** Tepe VRAM ≤ 6.800 MB (`vram_budget_mb`), p95 gecikme hedefte.

## Tamamlanan Deneyler ve Raporlar

- **T-13 (D0 + D1 Taban Çizgisi):**
  - Ana rapor (tam dev koşuları + `enterprise` + pilotlar + `tokens/s` + model seçimi): [reports/d0-d1.md](reports/d0-d1.md)
  - Tüm pilot/enterprise koşuları: [reports/d0-d1-pilot.md](reports/d0-d1-pilot.md)
  - Seçilen en iyi 2 model: `Hati-Glint-SQL-9B-v1` (`Q4_K_M`) ve `XiYanSQL-QwenCoder-7B-2504` (`Q5_K_M`) (`Qwen3-4B-Instruct-2507` hafif aday; `Arctic-Text2SQL-R1-7B` gecikme nedeniyle elendi).
- **T-14 (D2–D4 Şema Bağlama, RAG, Türkçe NLP):**
  - Rapor (D1→D2→D3→D4 ablatif karşılaştırma + McNemar/Bootstrap + E-08 kararı): [reports/d2-d4.md](reports/d2-d4.md)
  - Öne çıkan: `Hati-9B` `enterprise` D2 `9.2%` → D3/D4 **`34.2%`** (`+25.0 pp`, `Recall@5=100%`, `0` yanlış netleştirme); `XiYanSQL-7B` `birdturk` D2 `26.0%` → D3/D4 **`30.0%`**.
- **T-15 (D5 Güvenlik + D6 Yönlendirme, Oylama, Onarım, GBNF):**
  - Rapor (D4→D5→D6 güvenlik matrisi, hiperparametre ızgarası, GBNF karşılaştırması): [reports/d5-d6.md](reports/d5-d6.md)
  - Öne çıkan: **E2 = %100 (30/30)** ve `db_reached_unsafe = 0.00%`; `Hati-9B` `enterprise` D5 `32.50%` → D6 **`37.50%`** (`+5.00 pp`); `XiYanSQL-7B` `turspider` D5 `56.00%` → D6 **`78.00%`** (`+22.00 pp`, `p95=9.19s`); GBNF serbest üretime göre -10 pp ve 6.3–7.5× yavaş çıktığı için `grammar_constrained=false` seçildi.
- **T-16 (D7 Koşullu İnce Ayar Kararı):**
  - Hata analizi (D6 sonrası 70 başarısız örnek elle etiketlendi) ve karar raporu: [reports/d7-error-analysis.md](reports/d7-error-analysis.md)
  - Karar: **`D7 = uygulanmadı`** (`türkçe_lehçe = 0/70`, sistematik dil/lehçe hata sınıfı yok; baskın hata nedenleri şema projeksiyon/sütun eşleşmesi `%45.7` ve SQL mantığı/iş kuralı `%21.4`; ek olarak `enterprise_dataset.jsonl` 160/160 `eval` ayrımında ve `BIRDTurk` NC lisanslı olduğundan `ADR-0009` gereği eğitime giremez).
- **T-17 (D8 Tam Hibrit Sistem ve Ana Ablasyon Raporu):**
  - Ana ablasyon raporu (D0–D8 model × veri kümesi matrisi, McNemar/bootstrap Δ EX katkıları, SQLite + canlı PostgreSQL 16 güvenlik ve gecikme/VRAM özeti): [reports/ablation-summary.md](reports/ablation-summary.md)
  - Öne çıkan: `Hati-9B` `enterprise` D0 `%9.17` → D8 **`%37.50 EX`** (`+28.33 pp`, `p = 0.0000`); `XiYanSQL-7B` `turspider` D8 **`%74.00`** (`p95=8.66s`, D6 `%78.00`), `birdturk` D8 **`%30.00 EX`** (`p95=4.29s`); `ENT-097` KPI şablonu LLM çağrısı olmadan ~`0.33s` ve canlı PG16 doğrulaması geçti; **E2 = %100.0 (30/30)**, `db_reached_unsafe = 0.00%`.
