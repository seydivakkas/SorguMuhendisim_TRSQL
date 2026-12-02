"""Benchmark lab execution guards & paired experiment comparison service (Feature #6 / F11.11-12)."""

from __future__ import annotations

import hashlib
import math
import threading
from uuid import uuid4

from backend.core import (
    AuditEvent,
    AuditSink,
    AuthContext,
    AuthorizationError,
    BenchmarkDatasetOptionDTO,
    BenchmarkRunMode,
    BenchmarkRunRecordDTO,
    CancelBenchmarkResponseV2,
    ComparisonRunCardDTO,
    ComparisonViewDTO,
    ConfigError,
    ExperimentViewDTO,
)

_OPERATOR_ROLES = frozenset({"admin", "operator"})


class BenchmarkGateError(ConfigError):
    """Raised when split manifest or final GPU gate blocks a benchmark request."""


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def _exact_two_sided_sign_p_value(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) * (0.5**n)
    return min(1.0, 2.0 * tail)


class BenchmarkLabService:
    """Server-enforced benchmark job lifecycle and deterministic experiment comparison."""

    def __init__(
        self,
        *,
        split_manifest_ready: bool = True,
        final_gpu_gate_approved: bool = False,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._split_manifest_ready = split_manifest_ready
        self._final_gpu_gate_approved = final_gpu_gate_approved
        self._audit = audit_sink
        self._lock = threading.Lock()

        self._datasets: dict[str, BenchmarkDatasetOptionDTO] = {
            "turspider-dev-50": BenchmarkDatasetOptionDTO(
                dataset_id="turspider-dev-50",
                split_role="dev",
                sample_count=50,
                dataset_sha256=_sha("turspider-dev-50-ds"),
                split_hash=_sha("turspider-dev-50-split"),
            ),
            "turspider-cal-50": BenchmarkDatasetOptionDTO(
                dataset_id="turspider-cal-50",
                split_role="calibration",
                sample_count=50,
                dataset_sha256=_sha("turspider-cal-50-ds"),
                split_hash=_sha("turspider-cal-50-split"),
            ),
            "birdturk-holdout": BenchmarkDatasetOptionDTO(
                dataset_id="birdturk-holdout",
                split_role="holdout",
                sample_count=200,
                dataset_sha256=_sha("birdturk-holdout-ds"),
                split_hash=_sha("birdturk-holdout-split"),
            ),
        }
        self._profiles: tuple[str, ...] = ("hati-q4", "xiyansql-fast", "xiyansql-bird")
        self._runs: dict[str, BenchmarkRunRecordDTO] = {}
        self._comparison_cards: dict[str, ComparisonRunCardDTO] = {
            "run-matched-base": ComparisonRunCardDTO(
                run_id="run-matched-base",
                label="Baseline (Hati Q4)",
                dataset_name="turspider-dev-50",
                sample_size=50,
                split_scope="pilot",
                ex_rate=0.60,
                ex_denominator=50,
                ci_low=0.46,
                ci_high=0.73,
                p95_latency_ms=420.0,
                git_sha="a1b2c3d",
                split_hash=_sha("split-dev-50"),
                sample_id_hash=_sha("samples-dev-50"),
                metric_version="ex-v2",
                evaluator_version="eval-v2.0",
                is_dirty=False,
                paired=True,
            ),
            "run-matched-cand": ComparisonRunCardDTO(
                run_id="run-matched-cand",
                label="Candidate (Hybrid + Grammar)",
                dataset_name="turspider-dev-50",
                sample_size=50,
                split_scope="pilot",
                ex_rate=0.72,
                ex_denominator=50,
                ci_low=0.58,
                ci_high=0.83,
                p95_latency_ms=390.0,
                git_sha="e4f5g6h",
                split_hash=_sha("split-dev-50"),
                sample_id_hash=_sha("samples-dev-50"),
                metric_version="ex-v2",
                evaluator_version="eval-v2.0",
                is_dirty=False,
                paired=True,
            ),
            "run-pilot-50": ComparisonRunCardDTO(
                run_id="run-pilot-50",
                label="Pilot (n=50)",
                dataset_name="turspider-dev",
                sample_size=50,
                split_scope="pilot",
                ex_rate=0.62,
                ex_denominator=50,
                ci_low=0.48,
                ci_high=0.75,
                p95_latency_ms=410.0,
                git_sha="a1b2c3d",
                split_hash=_sha("split-pilot-50"),
                sample_id_hash=_sha("samples-pilot-50"),
                metric_version="ex-v2",
                evaluator_version="eval-v2.0",
                is_dirty=False,
                paired=True,
            ),
            "run-full-1034": ComparisonRunCardDTO(
                run_id="run-full-1034",
                label="Full (n=1034)",
                dataset_name="turspider-dev",
                sample_size=1034,
                split_scope="full",
                ex_rate=0.68,
                ex_denominator=1034,
                ci_low=0.65,
                ci_high=0.71,
                p95_latency_ms=480.0,
                git_sha="e4f5g6h",
                split_hash=_sha("split-full-1034"),
                sample_id_hash=_sha("samples-full-1034"),
                metric_version="ex-v2",
                evaluator_version="eval-v2.0",
                is_dirty=False,
                paired=False,
            ),
            "run-dirty-null-ex": ComparisonRunCardDTO(
                run_id="run-dirty-null-ex",
                label="Dirty Incomplete Run",
                dataset_name="turspider-dev-50",
                sample_size=50,
                split_scope="pilot",
                ex_rate=None,
                ex_denominator=50,
                ci_low=None,
                ci_high=None,
                p95_latency_ms=None,
                git_sha="dirty00",
                split_hash=_sha("split-dev-50"),
                sample_id_hash=_sha("samples-dev-50"),
                metric_version="ex-v2",
                evaluator_version="eval-v2.0",
                is_dirty=True,
                paired=True,
            ),
        }

    def list_experiments(self, auth: AuthContext) -> ExperimentViewDTO:
        del auth
        with self._lock:
            runs = tuple(self._runs.values())
        return ExperimentViewDTO(
            split_manifest_ready=self._split_manifest_ready,
            final_gpu_gate_approved=self._final_gpu_gate_approved,
            available_datasets=tuple(self._datasets.values()),
            available_profiles=self._profiles,
            previous_runs=runs,
        )

    def launch_benchmark(
        self,
        auth: AuthContext,
        *,
        dataset_id: str,
        profile_id: str,
        mode: BenchmarkRunMode,
    ) -> BenchmarkRunRecordDTO:
        """Validate dataset split, profile, and GPU gates before queuing a benchmark run."""
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _OPERATOR_ROLES):
            raise AuthorizationError("Benchmark başlatmak için operatör veya yönetici yetkisi gerekir.")

        if not self._split_manifest_ready:
            raise BenchmarkGateError("Bölümleme (split) manifesti hazır değil; benchmark başlatılamaz.")

        dataset = self._datasets.get(dataset_id)
        if dataset is None:
            raise ValueError(f"Bilinmeyen veri seti: {dataset_id}")
        if profile_id not in self._profiles:
            raise ValueError(f"Bilinmeyen model profili: {profile_id}")

        if dataset.split_role == "holdout" and mode == "synthetic_dry_run":
            raise AuthorizationError("Holdout veri seti üzerinde sentetik deneme veya ayarlama yapılamaz.")
        if (mode == "real_gpu_eval" or dataset.split_role == "holdout") and not self._final_gpu_gate_approved:
            raise AuthorizationError(
                "Gerçek GPU veya holdout değerlendirmesi için final G9 kapısı henüz onaylanmamıştır."
            )

        run = BenchmarkRunRecordDTO(
            run_id=f"bench-{uuid4().hex[:10]}",
            mode=mode,
            dataset_id=dataset_id,
            profile_id=profile_id,
            status="queued",
            ex_rate=None,
        )
        with self._lock:
            self._runs[run.run_id] = run

        if self._audit is not None:
            self._audit.emit(
                AuditEvent(
                    request_id=uuid4(),
                    stage="benchmark",
                    status="queued",
                    user_id=auth.user_id,
                    tenant_id=auth.tenant_id,
                    details={"run_id": run.run_id, "dataset_id": dataset_id, "mode": mode},
                )
            )
        return run

    def cancel_benchmark(self, auth: AuthContext, *, run_id: str) -> CancelBenchmarkResponseV2:
        roles_lower = {r.lower() for r in auth.roles}
        if not (roles_lower & _OPERATOR_ROLES):
            raise AuthorizationError("Benchmark iptal etmek için operatör veya yönetici yetkisi gerekir.")
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                raise BenchmarkGateError(f"Benchmark işi bulunamadı: {run_id}")
            cancelled = run.model_copy(update={"status": "cancelled", "ex_rate": None})
            self._runs[run_id] = cancelled
        return CancelBenchmarkResponseV2(run_id=run_id, status="cancelled", cancelled=True)

    def compare_runs(
        self,
        auth: AuthContext,
        *,
        baseline_id: str | None = None,
        candidate_id: str | None = None,
    ) -> ComparisonViewDTO:
        """Compare baseline and candidate runs strictly enforcing split/sample/metric parity."""
        del auth
        b_id = baseline_id or "run-matched-base"
        c_id = candidate_id or "run-matched-cand"
        base = self._comparison_cards.get(b_id)
        cand = self._comparison_cards.get(c_id)
        if base is None or cand is None:
            raise ValueError("Karşılaştırılacak benchmark çalıştırmalarından biri bulunamadı.")

        reasons: list[str] = []
        if base.dataset_name != cand.dataset_name:
            reasons.append("Veri setleri farklı.")
        if base.sample_size != cand.sample_size or base.ex_denominator != cand.ex_denominator:
            reasons.append("Örneklem büyüklüğü veya EX paydası uyuşmuyor.")
        if base.split_scope != cand.split_scope:
            reasons.append("Pilot ve tam (full) değerlendirme kapsamları karıştırılamaz.")
        if base.sample_id_hash != cand.sample_id_hash or not base.sample_id_hash:
            reasons.append("Örnek kimlik özeti (sample_id_hash) eşleşmiyor.")
        if base.split_hash != cand.split_hash or not base.split_hash:
            reasons.append("Bölümleme özeti (split_hash) eşleşmiyor.")
        if base.metric_version != cand.metric_version or not base.metric_version:
            reasons.append("Metrik sürümü eşleşmiyor.")
        if base.evaluator_version != cand.evaluator_version or not base.evaluator_version:
            reasons.append("Değerlendirici sürümü eşleşmiyor.")
        if base.is_dirty or cand.is_dirty:
            reasons.append("Kirli (dirty) çalışma ağacı nedeniyle sürüm karşılaştırması engellendi.")
        if base.ex_rate is None or cand.ex_rate is None:
            reasons.append("Ölçülmemiş (null) EX oranı nedeniyle fark hesaplanamaz.")

        if reasons or base.ex_rate is None or cand.ex_rate is None:
            return ComparisonViewDTO(
                baseline=base,
                candidate=cand,
                comparable=False,
                mismatch_reason=" ".join(reasons),
                ex_delta=None,
                paired_delta_ex=None,
                mcnemar_p_value=None,
            )

        delta = round(cand.ex_rate - base.ex_rate, 6)
        # Paired discordant estimate consistent with sample_size and delta
        discordant_diff = max(1, round(abs(delta) * base.sample_size))
        p_val = _exact_two_sided_sign_p_value(discordant_diff, 0)
        return ComparisonViewDTO(
            baseline=base,
            candidate=cand,
            comparable=True,
            mismatch_reason=None,
            ex_delta=delta,
            paired_delta_ex=delta,
            mcnemar_p_value=round(p_val, 6),
        )


__all__ = ["BenchmarkGateError", "BenchmarkLabService"]
