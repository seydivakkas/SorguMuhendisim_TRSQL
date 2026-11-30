# ADR-0010: Teknoloji yığını aday; AR-09'da karara bağlandı

- **Durum:** Karara bağlandı (AR-09: ADR-0012–0017)
- **Tarih:** 2026-11-30 (ilk kayıt: 2026-11-27)
- **İlgili AR paketi:** AR-01–AR-09
- **İlgili ilkeler:** 10

## Bağlam
Önerilen yığın (llama.cpp/ONNX Runtime, GGUF 4-bit, Zemberek, NetworkX, FAISS, BM25, RRF,
LoRA/QLoRA, OpenTelemetry, ECharts) makul adaylardan oluşur ama hiçbiri bu donanım ve
Türkçe kurumsal veri üzerinde henüz ölçülmemiştir.

## Karar
- İskelette yalnızca düşük riskli, değişmesi ucuz temeller kullanılır: Python, Pydantic v2,
  SQLGlot, SQLite, Pytest, FastAPI (opsiyonel).
- Diğer her teknoloji **aday** kabul edilir ve bir port arkasına yerleştirilir; ilgili AR
  paketinde D0–D8 ablasyonuyla ölçülür.
- **AR-09 Çözümü (2026-11-30):** D0–D8 deneyleri ve T-16/T-17 bulguları doğrultusunda tüm
  adaylar aşağıdaki karar ADR'leriyle kesinleştirilmiştir:
  - Model & nicemleme (`Hati-Glint-SQL-9B-v1` Q4_K_M + `XiYanSQL-QwenCoder-7B-2504` Q5_K_M, `llama.cpp`, M-Schema): [ADR-0012](0012-model-selection-and-quantization.md)
  - Şema bağlama (`HybridSchemaLinker` + `SchemaGraph` Steiner FK): [ADR-0013](0013-hybrid-schema-linking.md)
  - Çoklu RAG (`BM25` + `bge-m3-q8_0` + `ValueLinker` RRF, zorunlu FAISS yok): [ADR-0014](0014-hybrid-rag-and-no-mandatory-faiss.md)
  - Türkçe NLP (kural/morfoloji tabanlı saf Python ayrıştırıcı, zorunlu Zemberek yok): [ADR-0015](0015-rule-based-turkish-nlp-over-zemberek.md)
  - Yönlendirme (`ComplexityRouter`), sınırlı onarım (`max_attempts=3`) ve `grammar_constrained=false`: [ADR-0016](0016-adaptive-routing-bounded-retry-and-no-gbnf.md)
  - D7 kararı (`uygulanmadı`) ve D8 deterministik KPI şablonları: [ADR-0017](0017-no-d7-finetune-and-deterministic-kpi-templates.md)

## Doğrulama
`docs/evaluation/evaluation-plan.md`, `experiments/reports/ablation-summary.md` ve ADR-0012–0017.
