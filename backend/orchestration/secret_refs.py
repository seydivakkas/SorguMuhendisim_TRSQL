"""Secret reference resolution at the adapter boundary with masked logging (V2/F6.04)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Literal

from pydantic import Field, model_validator

from backend.core.contracts import Contract
from backend.core.errors import ConfigError
from backend.observability import mask_sensitive


class SecretReference(Contract):
    """Non-secret pointer to an environment secret (never stores plaintext DSN/password)."""

    ref_name: str = Field(min_length=1)
    source: Literal["env"] = "env"
    masked_preview: str = "***"

    @model_validator(mode="after")
    def _reject_literal_secret(self) -> SecretReference:
        raw = self.ref_name.strip()
        lowered = raw.lower()
        if (
            "://" in raw
            or "@" in raw
            or "password=" in lowered
            or "pwd=" in lowered
            or "host=" in lowered
            or "/" in raw
            or "\\" in raw
        ):
            raise ValueError(
                "SecretReference içine düz metin DSN veya parola yazılamaz; ortam değişkeni adı verin."
            )
        return self


def resolve_secret_ref(
    ref: SecretReference,
    *,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Resolve ``ref`` from ``environ`` solely at the adapter boundary."""
    env = os.environ if environ is None else environ
    value = (env.get(ref.ref_name) or "").strip()
    if not value:
        raise ConfigError(f"Gizli referans ortam değişkeni tanımlı değil: {ref.ref_name}")
    return value


def mask_secret_in_text(text: str, *, resolved_secret: str | None = None) -> str:
    """Mask known resolved secret values first, then apply KVKK/DSN log masking."""
    redacted = text.replace(resolved_secret, "***") if resolved_secret else text
    return mask_sensitive(redacted)


__all__ = ["SecretReference", "mask_secret_in_text", "resolve_secret_ref"]
