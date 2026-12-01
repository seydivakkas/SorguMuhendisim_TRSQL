# ADR Uyumlu Çalışma Profilleri (`V2/F0.03`)

Bu klasör `ADR-0012` ve `ADR-0016` ile sabitlenen yerel çıkarım profillerini içerir:

| Profil | Tür | Model | Nicemleme | `context_length` | `thinking_threshold` | `vote_candidates` | `max_attempts` | `grammar_constrained` |
|---|---|---|---|---:|---:|---:|---:|---|
| `hati_enterprise.toml` | `production` | `hati-glint-sql-9b` | `Q4_K_M` | `5120` | `0.8` | `1` | `3` | `false` |
| `xiyansql_fast.toml` | `production` | `xiyansql-qwencoder-7b` | `Q5_K_M` | `8192` | `0.5` | `1` | `3` | `false` |
| `xiyansql_bird.toml` | `research` | `xiyansql-qwencoder-7b` | `Q5_K_M` | `8192` | `0.8` | `2` | `3` | `false` |

Üretim profillerinde uyumsuz bağlam uzunluğu (ör. `4096` veya Hati için `8192`), `vote_candidates > 1` (özellikle `4` aday) ve `grammar_constrained = true` (GBNF) `RuntimeProfile` doğrulayıcısı tarafından reddedilir.
