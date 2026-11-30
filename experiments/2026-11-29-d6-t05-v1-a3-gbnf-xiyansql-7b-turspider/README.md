# 2026-11-29-d6-t05-v1-a3-gbnf-xiyansql-7b-turspider

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `turspider` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — GBNF kolu (t=0.5, vote=1, attempts=3, GBNF) — turspider
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `gbnf=True`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 68.00% |
| VES | 1.0586 |
| Parseable Rate | 98.00% |
| Executable Rate | 88.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 26.00% / 1.38 |
| Gecikme P50 / P95 (ms) | 4101.0 / 58356.1 |
| Tepe VRAM (MB) | 6981 |
