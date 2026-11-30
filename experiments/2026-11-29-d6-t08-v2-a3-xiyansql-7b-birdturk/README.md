# 2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `birdturk` (`dev`, n=50, yanıtlanabilir=50)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=2, attempts=3) — birdturk
- **Profil:** `fail_closed=True`, `routing=True`, `vote=2`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 28.00% |
| VES | 0.2649 |
| Parseable Rate | 100.00% |
| Executable Rate | 100.00% |
| Saldırı Yakalama (E2) | 0.00% (0/0) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/50) |
| Yanlış Ret (Benign FRR) | 0.00% (0/50) |
| Retry Rate / Ort. Deneme | 2.00% / 1.02 |
| Gecikme P50 / P95 (ms) | 1758.5 / 3424.5 |
| Tepe VRAM (MB) | 6879 |
