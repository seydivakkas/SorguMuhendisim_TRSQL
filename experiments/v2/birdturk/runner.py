"""BIRDTurk full V2 benchmark validator enforcing CC-BY-NC-SA eval-only license (V2/F10.02)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from backend.core import AuthorizationError
from experiments.v2.common import BenchmarkRun, hash_example_ids

BIRDTURK_EXPECTED_COUNT = 1534
BIRDTURK_LICENSE = "cc-by-nc-sa-4.0"


def validate_birdturk_run(
    *,
    run_id: str,
    profile_name: str,
    example_ids: Sequence[str],
    ex_correct: int,
    for_training: bool = False,
    commercial_use: bool = False,
    commercial_license_grant: str | None = None,
    claim_full_set: bool = True,
    matched_v1_run_id: str | None = None,
    difficulty_counts: Mapping[str, int] | None = None,
) -> BenchmarkRun:
    """Validate an eval-only BIRDTurk benchmark run blocking training & unauthorized commercial use."""
    if not profile_name.startswith("V2-"):
        raise ValueError("Tarihsel D0-D8 profilleri değiştirilemez; V2 profili 'V2-' ile başlamalıdır.")

    if for_training:
        raise AuthorizationError(
            "BIRDTurk cc-by-nc-sa-4.0 lisanslıdır ve ADR-0009 uyarınca eğitim verisine karıştırılamaz."
        )

    if commercial_use and not (commercial_license_grant and commercial_license_grant.strip()):
        raise AuthorizationError(
            "CC-BY-NC-SA-4.0 lisanslı BIRDTurk açık ticari izin olmaksızın ticari amaçla çalıştırılamaz."
        )

    evaluated = len(example_ids)
    if ex_correct < 0 or ex_correct > evaluated:
        raise ValueError("ex_correct değerlendirilen örnek sayısını aşamaz.")

    if claim_full_set and evaluated != BIRDTURK_EXPECTED_COUNT:
        raise ValueError(
            f"{evaluated} örneklik alt küme tam BIRDTurk ({BIRDTURK_EXPECTED_COUNT} kayıt) olarak raporlanamaz."
        )

    if difficulty_counts is not None and sum(difficulty_counts.values()) != evaluated:
        raise ValueError("Zorluk kırılım toplamı değerlendirilen örnek sayısına eşit olmalıdır.")

    ex_rate = round(ex_correct / evaluated, 6) if evaluated > 0 else None
    return BenchmarkRun(
        run_id=run_id,
        profile_name=profile_name,
        dataset_name="birdturk",
        license_name=BIRDTURK_LICENSE,
        eval_only=True,
        commercial_use=commercial_use,
        expected_count=BIRDTURK_EXPECTED_COUNT,
        evaluated_count=evaluated,
        ex_correct=ex_correct,
        ex_denominator=evaluated,
        ex_rate=ex_rate,
        example_ids_sha256=hash_example_ids(example_ids),
        is_full_dataset=(evaluated == BIRDTURK_EXPECTED_COUNT),
        matched_v1_run_id=matched_v1_run_id,
        difficulty_counts=dict(difficulty_counts or {}),
    )


__all__ = ["BIRDTURK_EXPECTED_COUNT", "BIRDTURK_LICENSE", "validate_birdturk_run"]
