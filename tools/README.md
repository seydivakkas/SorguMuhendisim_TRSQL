# tools/ — Geliştirici araçları

- `check_boundaries.py` — `backend/boundaries.toml` modül sınırlarını denetler (CI gate G3).
- `baseline_manifest.py` — v1.0 referans sürüm manifestini (`docs/releases/v1-baseline-manifest.json`) üretir ve doğrular (`V2/F0.01`).
- `regression_inventory.py` — Pytest envanterini ve 166 güvenlik testi alt kümesini doğrular (`V2/F0.10`).
- `env_report.py` — Çevrimdışı donanım ve paket ortam raporunu toplar.
- `fetch_datasets.py` — Değerlendirme veri kümelerini indirir ve doğrular (`ADR-0009`).
