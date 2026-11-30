# 2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=1, attempts=3) — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 20.00% |
| VES | 0.2602 |
| Parseable Rate | 98.60% |
| Executable Rate | 83.22% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 30.14% / 1.49 |
| Gecikme P50 / P95 (ms) | 3219.9 / 20317.7 |
| Tepe VRAM (MB) | 7238 |
