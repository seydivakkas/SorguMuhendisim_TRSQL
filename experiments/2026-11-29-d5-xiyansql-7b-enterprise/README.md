# 2026-11-29-d5-xiyansql-7b-enterprise

- **Basamak:** D5 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-15 D5: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Fail-Closed L6+L7 Güvenlik + RBAC — enterprise
- **Profil:** `fail_closed=True`, `routing=False`, `vote=1`, `max_attempts=1`, `gbnf=False`
- **Git Commit:** `3562cb7`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 19.17% |
| VES | 0.2538 |
| Parseable Rate | 100.00% |
| Executable Rate | 71.23% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 0.00% / 1.00 |
| Gecikme P50 / P95 (ms) | 3185.1 / 6421.7 |
| Tepe VRAM (MB) | 6625 |
