"""Scoped, model-SHA-versioned column description embedding cache (V2/F1.02)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from pydantic import Field

from backend.core import Contract, ScopedSchemaRef
from backend.schema_linking.hybrid import EmbeddingPort


class ColumnEmbeddingKey(Contract):
    """Immutable cache key bound to model artifact hash, scope hash, and description digest."""

    model_sha: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    qualified_table: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    description_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ColumnEmbeddingStats(Contract):
    """Cache lookup statistics returned alongside resolved vectors."""

    hits: int = Field(ge=0)
    misses: int = Field(ge=0)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_sha: str


def _normalize_descriptor(
    qualified_table: str,
    column_name: str,
    data_type: str,
    approved_description: str,
) -> str:
    desc = " ".join(approved_description.strip().split())
    return f"{qualified_table.lower()}.{column_name.lower()} ({data_type.lower()}): {desc}".strip()


def _digest_text(text: str) -> str:
    payload = json.dumps(text, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ColumnEmbeddingCache:
    """In-memory vector cache invalidated whenever scope_hash, model_sha, or description changes."""

    def __init__(self) -> None:
        self._vectors: dict[ColumnEmbeddingKey, tuple[float, ...]] = {}

    def __len__(self) -> int:
        return len(self._vectors)

    def get_or_compute(
        self,
        scoped: ScopedSchemaRef,
        *,
        model_sha: str,
        descriptions: Mapping[str, str],
        embedder: EmbeddingPort,
    ) -> tuple[dict[tuple[str, str], tuple[float, ...]], ColumnEmbeddingStats]:
        """Return ``((qualified_table, column_name) -> vector, stats)`` using ``embedder`` on misses."""
        if not model_sha.strip():
            raise ValueError("model_sha boş olamaz.")

        norm_descs = {k.strip().lower(): v for k, v in descriptions.items()}
        pending: list[tuple[tuple[str, str], ColumnEmbeddingKey, str]] = []
        resolved: dict[tuple[str, str], tuple[float, ...]] = {}
        hits = 0

        for tbl in scoped.tables:
            for col in tbl.columns:
                qcol = f"{tbl.qualified_name.lower()}.{col.name.lower()}"
                bcol = f"{tbl.table_name.lower()}.{col.name.lower()}"
                approved_desc = norm_descs.get(qcol) or norm_descs.get(bcol) or ""
                norm_text = _normalize_descriptor(
                    tbl.qualified_name,
                    col.name,
                    col.data_type,
                    approved_desc,
                )
                key = ColumnEmbeddingKey(
                    model_sha=model_sha,
                    scope_hash=scoped.scope_hash,
                    qualified_table=tbl.qualified_name,
                    column_name=col.name,
                    description_hash=_digest_text(norm_text),
                )
                cached = self._vectors.get(key)
                target = (tbl.qualified_name, col.name)
                if cached is not None:
                    resolved[target] = cached
                    hits += 1
                else:
                    pending.append((target, key, norm_text))

        misses = len(pending)
        if pending:
            vectors = embedder.embed([item[2] for item in pending])
            if len(vectors) != len(pending):
                raise RuntimeError("EmbeddingPort döndürdüğü vektör sayısı girdiyle uyuşmuyor.")
            for (target, key, _), vec in zip(pending, vectors, strict=True):
                frozen_vec = tuple(float(x) for x in vec)
                self._vectors[key] = frozen_vec
                resolved[target] = frozen_vec

        stats = ColumnEmbeddingStats(
            hits=hits,
            misses=misses,
            scope_hash=scoped.scope_hash,
            model_sha=model_sha,
        )
        return resolved, stats


__all__ = [
    "ColumnEmbeddingCache",
    "ColumnEmbeddingKey",
    "ColumnEmbeddingStats",
]
