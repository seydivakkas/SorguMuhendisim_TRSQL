# 2026-11-29-d6-t08-v2-a1-xiyansql-7b-enterprise

- **Basamak:** D6 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D6: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Pareto D6 (t=0.8, v_t=0.8, vote=2, attempts=1) — enterprise
- **Profil:** `fail_closed=True`, `routing=True`, `vote=2`, `max_attempts=1`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 18.33% |
| VES | 0.2324 |
| Parseable Rate | 100.00% |
| Executable Rate | 71.23% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 0.00% / 1.00 |
| Gecikme P50 / P95 (ms) | 1777.1 / 12777.5 |
| Tepe VRAM (MB) | 6984 |
