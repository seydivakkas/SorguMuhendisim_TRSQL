"""Tests for V2/F5.06 lossless prompt deduplication and provenance preservation."""

from __future__ import annotations

import pytest

from backend.prompt_engine import CompressionIntegrityError, compress_prompt_lossless

_POLICY_HASH = "a" * 64


def test_v2_t_f5_06_01_deduplicates_tokens_while_keeping_mandatory_hashes_and_closure() -> None:
    """V2-T-F5.06-01: Token count decreases via deduplication while rules/closure stay identical."""
    res = compress_prompt_lossless(
        tenant_id="tenant-acme",
        policy_hash=_POLICY_HASH,
        system_prompt="Yalnızca   salt   okunur SQL üret.\n\n",
        mandatory_rules=(
            "İptal edilen siparişleri hariç tut.",
            "İptal edilen siparişleri   hariç   tut.",
            "Kiracı sınırı tenant_id='tenant-acme' korunur.",
        ),
        schema_blocks=(
            "TABLE sales.orders (id INTEGER PK, amount DECIMAL)",
            "TABLE sales.orders (id INTEGER PK,   amount DECIMAL)",
        ),
        optional_examples=(
            "SELECT COUNT(*) FROM sales.orders;",
            "SELECT COUNT(*) FROM sales.orders;",
        ),
        mandatory_tables=("sales.orders",),
    )

    assert res.provenance.compressed_tokens < res.provenance.original_tokens
    assert res.provenance.deduplicated_count == 3
    assert len(res.mandatory_rules) == 2
    assert len(res.provenance.rule_hashes) == 2
    assert res.provenance.mandatory_tables == ("sales.orders",)
    assert res.provenance.lossless_mandatory is True


def test_v2_t_f5_06_02_never_silently_drops_tenant_or_mandatory_table() -> None:
    """V2-T-F5.06-02: Missing tenant_id or dropped mandatory table fails explicitly."""
    with pytest.raises(CompressionIntegrityError):
        compress_prompt_lossless(
            tenant_id="  ",
            policy_hash=_POLICY_HASH,
            system_prompt="SQL üret",
            mandatory_rules=("Kural 1",),
            schema_blocks=("TABLE sales.orders (id INT)",),
            mandatory_tables=("sales.orders",),
        )

    with pytest.raises(CompressionIntegrityError):
        compress_prompt_lossless(
            tenant_id="tenant-acme",
            policy_hash=_POLICY_HASH,
            system_prompt="SQL üret",
            mandatory_rules=("Kural 1",),
            schema_blocks=("TABLE sales.customers (id INT)",),
            mandatory_tables=("sales.orders",),
        )
