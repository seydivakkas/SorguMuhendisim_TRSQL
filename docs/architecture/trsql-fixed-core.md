# TRSQL Fixed Core — tasarım sözleşmesi (02.12.2026)

Durum: önerilen geçiş; runtime henüz doğrulanmadı. Üretim kodundan toplu silme, gerçek GPU/PostgreSQL ve UI kabulü tamamlanmadan yapılmaz.

## Değiştirilemez kimlikler
- Tek üretken LLM: Qwen/Qwen3.5-2B. Başka model, fake production fallback, model seçimi veya LoRA yok. Model revision, GGUF dönüşümü ve SHA-256 ölçülüp kilitlenmeli. GGUF Q4_K_M başlangıç önerisi; gerçek smoke test zorunlu.
- Tek DB: PostgreSQL (başlangıç PostgreSQL 16), yalnız PostgreSQL SQL. SQLite import ve runtime yolları kaldırılmalı. Import işlemi ayrı sınırlı yazıcı rolle; sorgu işlemi SELECT-only rol, RLS, timeout, satır sınırı ve şema izin listesiyle.
- L4: şema kataloğu + sürümlü metrikler + onaylı iş kuralları + kaynak gösteren RAG. İlk sürümde BM25/lexical retrieval; vektör retrieval yalnız ölçülmüş katkı halinde. MeMo (arXiv:2605.15156) ayrı araştırma; ek eğitilmiş memory model gerektirir ve dinamik Excel şemalarının otoritesi olamaz.

## Tek yürütme hattı
L0 question → L1 authenticated connection scope → L2 NLP/clarification → L3 schema linking → L4 RAG/semantic rules → L5 deterministic approved KPI OR single Qwen candidate → L6 validation (rejected = stop; repairable = max 3 attempts including initial) → policy → risk-based HITL, exact SQL approval → L7 read-only PostgreSQL → L8 table/chart/deterministic report → L0 display. L9 logs every stage with request_id. No model or DB fallback, no synthetic output on errors. Preserve current mandatory HITL in production until reviewed.

## First code change
Authenticated UI must get real registered PostgreSQL connections from GET /v2/connections rather than static demo aliases. No implicit demo → conn-erp-a substitution. Keep scope invalidation, authorization and exact-SQL approval. Add unit cases for default connection, selected connection, ambiguous multi-connection and unavailable/SQLite exclusions. Current development/anonymous legacy path is not removed in this PR.

## Migration gates
1. Record browser network, API trace and model/PG health; fix registry identity; run real UI baseline.
2. Pin verified Qwen3.5-2B artifact and loader; replace profile selection and production fallback. Verify one model identity through /ready/details.
3. PostgreSQL-only import for XLSX/CSV, typed preview, explicit key mapping, safe limits and transaction rollback; introspection/index refresh and scope registration.
4. Consolidate V1/V2 orchestration to one server-owned plan lifecycle; keep security and exact approval. Archive legacy experiments and remove dead code only after dependency inventory and regression tests. Keep historical evidence in git.
5. End-to-end 100 cases: 80 analytical, 8 clarification, 8 rejection, one empty result, three injected failures. Assert status, reference SQL result equivalence, chart/data/report consistency, zero unauthorized query execution, no fallback, and real browser UI. Synthetic oracle is not measured model accuracy.

## Explicit non-goals
Do not merge until CI and real PostgreSQL + Qwen GPU acceptance. No main deletion, forced branch update, production security weakening or unsupported claims of successful execution.