# 2026-11-29-d5-xiyansql-7b-birdturk

- **Basamak:** D5 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `birdturk` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-15 D5: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Fail-Closed L6+L7 Güvenlik + RBAC — birdturk
- **Profil:** `fail_closed=True`, `routing=False`, `vote=1`, `max_attempts=1`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 30.00% |
| VES | 0.2900 |
| Parseable Rate | 100.00% |
| Executable Rate | 98.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 0.00% / 1.00 |
| Gecikme P50 / P95 (ms) | 1850.3 / 3165.2 |
| Tepe VRAM (MB) | 6616 |
