# 2026-11-30-d8-hati-9b-turspider

- **Basamak:** D8 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `turspider` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-17 D8: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Tam Hibrit Sistem (t=0.5, v_t=0.7, vote=1, attempts=3, KPI=False) — turspider
- **D6 Tabanına Göre Fark:** `+0.00 pp` (karşılaştırma: [`2026-11-29-d6-t05-v1-a3-hati-9b-turspider`](../2026-11-29-d6-t05-v1-a3-hati-9b-turspider/))
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `use_kpi_templates=True`, `gbnf=False`
- **Git Commit:** `5f8e575`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 74.00% |
| VES | 1.1236 |
| Parseable Rate | 98.00% |
| Executable Rate | 94.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 16.00% / 1.24 |
| Gecikme P50 / P95 (ms) | 1620.0 / 20044.9 |
| Tepe VRAM (MB) | 7219 |
