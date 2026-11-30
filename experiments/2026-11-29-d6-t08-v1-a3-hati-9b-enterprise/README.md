# 2026-11-29-d6-t08-v1-a3-hati-9b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=1, attempts=3) — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 37.50% |
| VES | 0.4804 |
| Parseable Rate | 99.32% |
| Executable Rate | 93.84% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 15.07% / 1.21 |
| Gecikme P50 / P95 (ms) | 4760.3 / 19122.1 |
| Tepe VRAM (MB) | 7293 |
