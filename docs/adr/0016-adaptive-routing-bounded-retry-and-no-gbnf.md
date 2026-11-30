# ADR-0016: Adaptif Yönlendirme, Sınırlı Onarım Döngüsü ve GBNF Kararı

- **Durum:** Kabul edildi
- **Tarih:** 2026-11-30
- **İlgili AR paketi:** AR-05, AR-09
- **İlgili ilkeler:** 05, 06, 07, 10

## Bağlam
Küçük yerel modeller basit sorgularda hızlı tek-atış üretimle yeterli doğruluk verirken çok tablolu/karmaşık sorgularda akıl yürütme (`<think>`), çoklu aday oylaması ve L6 geri bildirimli SQL onarımından yararlanabilir. Ancak sınırsız onarım veya ağır GBNF dilbilgisi kısıtlaması `p95 < 15 sn` gecikme hedefini ve doğruluğu bozabilir (ADR-0006).

## Karar
- **`ComplexityRouter` + tutarlılık oylaması (`backend/orchestration`):**
  - Genel amaçlı/hızlı profil (`turspider`, düşük karmaşıklık): `thinking_threshold = 0.5`, `vote_candidates = 1`, `max_attempts = 3`.
  - Karmaşık / çok-adımlı kurumsal & analitik profil (`enterprise`, `birdturk`): `thinking_threshold = 0.8`, `vote_threshold = 0.8`, `vote_candidates = 1` (`enterprise` hız/EX dengesi) veya `2` (`birdturk`), `max_attempts = 3`.
  - `max_attempts = 3` standart üst sınır olarak seçilmiştir (`1` yetersiz, `5` ek EX sağlamadan gecikmeyi büyütür); güvenlik ihlalleri (`Severity.SECURITY`) kesinlikle yeniden denenmez (ADR-0005).
- **GBNF kısıtlı kod çözme (`grammar_constrained = false`):** Üretim varsayılanında **kapalı** tutulur; SQL güvenliği ve sözdizimi bütünlüğü **L6 SQLGlot AST doğrulayıcısı + `PolicyEngine` + sınırlı onarım** ile sağlanır.

## Sonuçlar
**Olumlu:**
- `turspider (n=50, XiYanSQL-7B)`: `a1` (`%56.0 EX`) → **`t05-v1-a3` (`%78.0 EX`, `+22.0 pp`, `McNemar p = 0.0034`, `p95 = 9.19s`)**; `a5` ek kazanç sağlamadan (`%78.0`) maliyeti artırmıştır.
- `enterprise (n=190, Hati-9B)`: D5 (`%32.50`) → **`t08-v1-a3` (`%37.50 EX`, `+5.00 pp`, `p95 = 19.12s`)**; `vote=1` ve `vote=2` aynı doğruluğu (`%37.50`) verirken `vote=1` `p95`'i `29.66s → 19.12s` düşürmüştür.
- `birdturk (n=50, XiYanSQL-7B)`: **`t08-v2-a3`** ile **`%28.00 EX` (D6) / `%30.00 EX` (D8)** ve **`p95 = 3.42s – 4.29s`** elde edilmiştir (`t05` `24.59s` idi).
- `grammar_constrained = false` kararıyla hem `-10.0 pp` doğruluk kaybı hem `6.3×–7.5×` GBNF yavaşlaması önlenmiştir.

**Olumsuz / bedeli:**
- `enterprise` üzerinde onarılan zor sorgular (`~%15–%30` retry) `p95`'i `19.3s–19.9s` bandına taşır; katı `p95 < 15s` SLA gereken ortamlarda `max_attempts = 1` (`d6-t08-v2-a1`: `p95 = 12.78s`) profili seçilebilir.

## Değerlendirilen alternatifler
| Alternatif | Neden seçilmedi |
|---|---|
| `grammar_constrained = true` (GBNF) | `turspider`'da EX'i `-10.0 pp` düşürdü (`%78.0 → %68.0`) ve `p95`'i `9.19s → 58.36s` (`v1`) / `102.07s` (`v2`) yavaşlattı (`../../experiments/2026-11-29-d6-t05-v1-a3-gbnf-xiyansql-7b-turspider/`). |
| `max_attempts = 5` | `turspider` ve `enterprise`'da ek EX kazancı sağlamadan `p95`'i `43.72s`'ye çıkardı (`../../experiments/2026-11-29-d6-t08-v2-a5-xiyansql-7b-enterprise/`). |
| `vote_candidates = 4` | Ek EX kazancı vermeden `p95`'i iki katına çıkardı (`../../experiments/2026-11-29-d6-t08-v4-a3-xiyansql-7b-enterprise/`). |

## Doğrulama
- [`2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider`](../../experiments/2026-11-29-d6-t05-v1-a3-xiyansql-7b-turspider/)
- [`2026-11-29-d6-t05-v1-a3-gbnf-xiyansql-7b-turspider`](../../experiments/2026-11-29-d6-t05-v1-a3-gbnf-xiyansql-7b-turspider/)
- [`2026-11-29-d6-t08-v1-a3-hati-9b-enterprise`](../../experiments/2026-11-29-d6-t08-v1-a3-hati-9b-enterprise/)
- [`2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk`](../../experiments/2026-11-29-d6-t08-v2-a3-xiyansql-7b-birdturk/)
- [D5–D6 raporu](../../experiments/reports/d5-d6.md)
