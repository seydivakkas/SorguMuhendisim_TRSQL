# 2026-11-29-d6-t08-v2-a3-hati-9b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=2, attempts=3) — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=2`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 37.50% |
| VES | 0.4763 |
| Parseable Rate | 98.63% |
| Executable Rate | 95.21% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 14.38% / 1.18 |
| Gecikme P50 / P95 (ms) | 4727.4 / 29657.8 |
| Tepe VRAM (MB) | 7269 |
