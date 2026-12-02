# F01 Fixed Core profile (migration only; acceptance HOLD)

`configs/fixed_core.toml` enables the Qwen3.5-2B/PostgreSQL gate.
Set TRSQL_CONFIG=configs/fixed_core.toml, TRSQL_DB_DIALECT=postgres, TRSQL_PIPELINE=hybrid,
TRSQL_PG_SCHEMAS=trsql_demo, and use a dedicated test DSN and scoped local auth.
TRSQL_MODEL_PATH must point to Qwen3.5-2B-Q4_K_M.gguf from the pinned Unsloth revision.
Expected SHA256 is embedded in backend/model_engine/fixed_core.py, not chosen from the environment.
Official upstream is Qwen/Qwen3.5-2B; Unsloth is a third-party GGUF conversion.
Download once during preparation; inference stays offline. Actual hash comparison and
GPU load occur during startup. There is no model substitution in this profile.
No additional learned embedding model is loaded in the profile; BM25 and deterministic
hash-based linking still need retrieval quality evaluation. This is not a MeMo implementation.

Legacy configurations remain for existing regressions until the real UI and 100-case gates pass.
This does not yet remove every legacy admin/import endpoint or enforce this profile for all deployments.
Production auth and HITL are unchanged. No PASS until the model loads, generates SQL, PostgreSQL
executes it, and UI renders the actual report.
