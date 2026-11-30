# 2026-11-29-d6-t05-v1-a3-xiyansql-7b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — ComplexityRouter t=0.5, vote=1, attempts=3 — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 22.50% |
| VES | 0.2943 |
| Parseable Rate | 98.40% |
| Executable Rate | 84.00% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 1.05% (2/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 36.30% / 1.66 |
| Gecikme P50 / P95 (ms) | 7793.2 / 32198.2 |
| Tepe VRAM (MB) | 6826 |
