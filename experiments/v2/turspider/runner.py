"""TURSpider full V2 benchmark validator enforcing 1,034 exact-ID parity (V2/F10.01)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from experiments.v2.common import BenchmarkRun, hash_example_ids

TURSPIDER_EXPECTED_COUNT = 1034


def validate_turspider_run(
    *,
    run_id: str,
    profile_name: str,
    example_ids: Sequence[str],
    ex_correct: int,
    claim_full_set: bool = True,
    matched_v1_ids: Sequence[str] | None = None,
    matched_v1_run_id: str | None = None,
    license_name: str = "cc-by-sa-4.0",
    difficulty_counts: Mapping[str, int] | None = None,
) -> BenchmarkRun:
    """Build a verified TURSpider ``BenchmarkRun`` blocking pilot misrepresentation."""
    if not profile_name.startswith("V2-"):
        raise ValueError("Tarihsel D0-D8 profilleri değiştirilemez; V2 profili 'V2-' ile başlamalıdır.")

    evaluated = len(example_ids)
    if ex_correct < 0 or ex_correct > evaluated:
        raise ValueError("ex_correct değerlendirilen örnek sayısını aşamaz.")

    if claim_full_set and evaluated != TURSPIDER_EXPECTED_COUNT:
        raise ValueError(
            f"{evaluated} örneklik alt küme tam TURSpider ({TURSPIDER_EXPECTED_COUNT} kayıt) olarak raporlanamaz."
        )

    ids_hash = hash_example_ids(example_ids)
    if matched_v1_ids is not None and hash_example_ids(matched_v1_ids) != ids_hash:
        raise ValueError("V1 ve V2 örnek kimlik (ID) kümesi birebir eşleşmiyor.")

    if difficulty_counts is not None and sum(difficulty_counts.values()) != evaluated:
        raise ValueError("Zorluk kırılım toplamı değerlendirilen örnek sayısına eşit olmalıdır.")

    ex_rate = round(ex_correct / evaluated, 6) if evaluated > 0 else None
    return BenchmarkRun(
        run_id=run_id,
        profile_name=profile_name,
        dataset_name="turspider",
        license_name=license_name,
        eval_only=True,
        commercial_use=False,
        expected_count=TURSPIDER_EXPECTED_COUNT,
        evaluated_count=evaluated,
        ex_correct=ex_correct,
        ex_denominator=evaluated,
        ex_rate=ex_rate,
        example_ids_sha256=ids_hash,
        is_full_dataset=(evaluated == TURSPIDER_EXPECTED_COUNT),
        matched_v1_run_id=matched_v1_run_id,
        difficulty_counts=dict(difficulty_counts or {}),
    )


__all__ = ["TURSPIDER_EXPECTED_COUNT", "validate_turspider_run"]
