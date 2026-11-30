# 2026-11-29-d6-t08-v4-a3-xiyansql-7b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=4, attempts=3) — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=4`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 20.00% |
| VES | 0.2529 |
| Parseable Rate | 97.95% |
| Executable Rate | 89.73% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 26.71% / 1.38 |
| Gecikme P50 / P95 (ms) | 2425.3 / 43207.5 |
| Tepe VRAM (MB) | 7074 |
