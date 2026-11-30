# 2026-11-30-d8-hati-9b-birdturk

- **Basamak:** D8 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `birdturk` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-17 D8: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Tam Hibrit Sistem (t=0.8, v_t=0.8, vote=2, attempts=3, KPI=False) — birdturk
- **D6 Tabanına Göre Fark:** `+0.00 pp` (karşılaştırma: [`2026-11-29-d6-t08-v2-a3-hati-9b-birdturk`](../2026-11-29-d6-t08-v2-a3-hati-9b-birdturk/))
- **Profil:** `fail_closed=True`, `routing=True`, `vote=2`, `max_attempts=3`, `use_kpi_templates=True`, `gbnf=False`
- **Git Commit:** `5f8e575`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 20.00% |
| VES | 0.2035 |
| Parseable Rate | 96.00% |
| Executable Rate | 94.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 12.00% / 1.18 |
| Gecikme P50 / P95 (ms) | 3505.9 / 34898.3 |
| Tepe VRAM (MB) | 7221 |
