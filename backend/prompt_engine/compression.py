"""Lossless prompt deduplication & compression preserving rule hashes and tenant closures (V2/F5.06)."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Sequence

from pydantic import Field

from backend.core.contracts import Contract
from backend.core.errors import ConfigError


class CompressionIntegrityError(ConfigError):
    """Raised if mandatory rules, rule hashes, tenant metadata, or tables would be lost."""


class PromptProvenance(Contract):
    """Integrity provenance recording preserved rules, tenant binding, and token savings."""

    tenant_id: str = Field(min_length=1)
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    rule_hashes: tuple[str, ...] = ()
    mandatory_tables: tuple[str, ...] = ()
    original_tokens: int = Field(ge=0)
    compressed_tokens: int = Field(ge=0)
    deduplicated_count: int = Field(ge=0)
    lossless_mandatory: bool = True


class CompressedPromptResult(Contract):
    """Compressed prompt blocks paired with verifiable :class:`PromptProvenance`."""

    system_prompt: str
    mandatory_rules: tuple[str, ...]
    schema_blocks: tuple[str, ...]
    examples: tuple[str, ...]
    provenance: PromptProvenance


def _default_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def _normalize_block(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.strip().splitlines()]
    return "\n".join(line for line in lines if line)


def _deduplicate(items: Sequence[str]) -> tuple[tuple[str, ...], int]:
    seen: dict[str, None] = {}
    removed = 0
    for item in items:
        norm = _normalize_block(item)
        if not norm:
            continue
        if norm in seen:
            removed += 1
        else:
            seen[norm] = None
    return tuple(seen.keys()), removed


def _hash_rule(rule: str) -> str:
    return hashlib.sha256(rule.encode("utf-8")).hexdigest()


def compress_prompt_lossless(
    *,
    tenant_id: str,
    policy_hash: str,
    system_prompt: str,
    mandatory_rules: Sequence[str],
    schema_blocks: Sequence[str],
    optional_examples: Sequence[str] = (),
    mandatory_tables: Sequence[str] = (),
    token_counter: Callable[[str], int] | None = None,
) -> CompressedPromptResult:
    """Deduplicate whitespace and repeated blocks while verifying zero loss of mandatory rules/closure."""
    if not tenant_id.strip():
        raise CompressionIntegrityError("tenant_id sıkıştırma sırasında boş olamaz.")

    count = token_counter or _default_tokens

    raw_joined = "\n".join([system_prompt, *mandatory_rules, *schema_blocks, *optional_examples])
    orig_tokens = count(raw_joined)

    comp_system = _normalize_block(system_prompt)
    comp_rules, rem_rules = _deduplicate(mandatory_rules)
    comp_schema, rem_schema = _deduplicate(schema_blocks)
    comp_examples, rem_ex = _deduplicate(optional_examples)

    expected_rule_hashes = tuple(
        dict.fromkeys(_hash_rule(_normalize_block(r)) for r in mandatory_rules if _normalize_block(r))
    )
    actual_rule_hashes = tuple(_hash_rule(r) for r in comp_rules)
    if set(expected_rule_hashes) != set(actual_rule_hashes):
        raise CompressionIntegrityError("Zorunlu iş kuralı özeti sıkıştırma sırasında kayboldu.")

    joined_schema = "\n".join(comp_schema).lower()
    for tbl in mandatory_tables:
        if tbl.strip() and tbl.strip().lower() not in joined_schema:
            raise CompressionIntegrityError(f"Zorunlu şema tablosu sıkıştırma sonrası bulunamadı: {tbl}")

    comp_joined = "\n".join([comp_system, *comp_rules, *comp_schema, *comp_examples])
    comp_tokens = count(comp_joined)

    provenance = PromptProvenance(
        tenant_id=tenant_id,
        policy_hash=policy_hash,
        rule_hashes=actual_rule_hashes,
        mandatory_tables=tuple(mandatory_tables),
        original_tokens=orig_tokens,
        compressed_tokens=comp_tokens,
        deduplicated_count=rem_rules + rem_schema + rem_ex,
        lossless_mandatory=True,
    )

    return CompressedPromptResult(
        system_prompt=comp_system,
        mandatory_rules=comp_rules,
        schema_blocks=comp_schema,
        examples=comp_examples,
        provenance=provenance,
    )


__all__ = [
    "CompressedPromptResult",
    "CompressionIntegrityError",
    "PromptProvenance",
    "compress_prompt_lossless",
]
