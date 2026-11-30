# 2026-11-30-d8-hati-9b-enterprise

- **Basamak:** D8 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-17 D8: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Tam Hibrit Sistem (t=0.8, v_t=0.8, vote=1, attempts=3, KPI=True) — enterprise
- **D6 Tabanına Göre Fark:** `+0.00 pp` (karşılaştırma: [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/))
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `use_kpi_templates=True`, `gbnf=False`
- **Git Commit:** `5f8e575`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 37.50% |
| VES | 0.4837 |
| Parseable Rate | 99.32% |
| Executable Rate | 93.84% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 15.07% / 1.21 |
| Gecikme P50 / P95 (ms) | 4719.5 / 19313.1 |
| Tepe VRAM (MB) | 7208 |
