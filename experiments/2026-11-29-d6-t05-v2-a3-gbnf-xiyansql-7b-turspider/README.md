# 2026-11-29-d6-t05-v2-a3-gbnf-xiyansql-7b-turspider

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `turspider` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — GBNF kolu (t=0.5, vote=2, attempts=3, GBNF) — turspider
- **Profil:** `fail_closed=True`, `routing=True`, `vote=2`, `max_attempts=3`, `gbnf=True`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 68.00% |
| VES | 1.0456 |
| Parseable Rate | 98.00% |
| Executable Rate | 86.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 26.00% / 1.38 |
| Gecikme P50 / P95 (ms) | 3795.1 / 102072.2 |
| Tepe VRAM (MB) | 6959 |
