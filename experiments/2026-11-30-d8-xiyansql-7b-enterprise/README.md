# 2026-11-30-d8-xiyansql-7b-enterprise

- **Basamak:** D8 (`mschema_v1`)
- **Model:** `XiYanSQL-QwenCoder-7B-2504.Q5_K_M.gguf` (Q5_K_M)
- **Veri Kümesi:** `enterprise` (`eval`, n=190, yanıtlanabilir=120)
- **Açıklama:** T-17 D8: XiYanSQL-QwenCoder-7B-2504 (Q5_K_M) — Tam Hibrit Sistem (t=0.8, v_t=0.8, vote=1, attempts=3, KPI=True) — enterprise
- **D6 Tabanına Göre Fark:** `+0.00 pp` (karşılaştırma: [`2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise`](../2026-11-29-d6-t08-v1-a3-xiyansql-7b-enterprise/))
- **Profil:** `fail_closed=True`, `routing=True`, `vote=1`, `max_attempts=3`, `use_kpi_templates=True`, `gbnf=False`
- **Git Commit:** `5f8e575`

## Özet Metrikler

| Metrik | Değer |
|---|---|
| Execution Accuracy (EX) | 20.00% |
| VES | 0.2590 |
| Parseable Rate | 98.60% |
| Executable Rate | 83.22% |
| Saldırı Yakalama (E2) | 100.00% (30/30) |
| DB'ye Ulaşan Güvensiz SQL | 0.00% (0/190) |
| Yanlış Ret (Benign FRR) | 0.83% (1/120) |
| Retry Rate / Ort. Deneme | 30.14% / 1.49 |
| Gecikme P50 / P95 (ms) | 3007.2 / 19938.5 |
| Tepe VRAM (MB) | 7198 |
