# 2026-11-29-d6-t07-v1-a3-xiyansql-7b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — ComplexityRouter t=0.7, vote=1, attempts=3 — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 19.17% |
| VES | 0.2447 |
| Parseable Rate | 99.26% |
| Executable Rate | 84.44% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 30.82% / 1.55 |
| Gecikme P50 / P95 (ms) | 3473.8 / 19665.0 |
| Tepe VRAM (MB) | 7006 |
