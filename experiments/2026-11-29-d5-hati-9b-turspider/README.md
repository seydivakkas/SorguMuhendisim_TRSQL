# 2026-11-29-d5-hati-9b-turspider

- **Basamak:** D5 (`mschema_v1`)
- **Model:** `Hati-Glint-SQL-9B-v1.Q4_K_M.gguf` (Q4_K_M)
- **Veri Kümesi:** `turspider` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-15 D5: Hati-Glint-SQL-9B-v1 (Q4_K_M) — Fail-Closed L6+L7 Güvenlik + RBAC — turspider
- **Profil:** `fail_closed=True`, `routing=False`, `vote=1`, `max_attempts=1`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 68.00% |
| VES | 1.0551 |
| Parseable Rate | 100.00% |
| Executable Rate | 84.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 0.00% / 1.00 |
| Gecikme P50 / P95 (ms) | 1700.6 / 2967.9 |
| Tepe VRAM (MB) | 6689 |
