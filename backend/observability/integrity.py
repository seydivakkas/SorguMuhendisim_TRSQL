"""Redacted audit hash chain and optional trusted-key checkpoint verification (V2/F8.08)."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Sequence

from pydantic import Field

from backend.core.contracts import AuditEvent, Contract
from backend.core.errors import SecurityViolation
from backend.observability.masking import mask_sensitive

GENESIS_HASH = "0" * 64


class AuditEnvelope(Contract):
    """Chained audit envelope containing masked event data and integrity digest."""

    sequence: int = Field(ge=0)
    event: AuditEvent
    prev_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    entry_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    checkpoint_hmac: str | None = None
    tamper_proof_claimed: bool = False


def _redact_event(event: AuditEvent) -> AuditEvent:
    masked_details = {k: mask_sensitive(v) for k, v in sorted(event.details.items())}
    return event.model_copy(update={"details": masked_details})


def _canonical_event_payload(event: AuditEvent) -> str:
    payload = {
        "request_id": str(event.request_id),
        "stage": event.stage,
        "status": event.status,
        "user_id": event.user_id,
        "tenant_id": event.tenant_id,
        "timestamp": event.timestamp.isoformat(),
        "details": dict(sorted(event.details.items())),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _compute_entry_hash(prev_hash: str, redacted_event: AuditEvent) -> str:
    canonical = _canonical_event_payload(redacted_event)
    return hashlib.sha256(f"{prev_hash}||{canonical}".encode()).hexdigest()


def _compute_checkpoint_hmac(key: bytes, sequence: int, entry_hash: str) -> str:
    msg = f"{sequence}:{entry_hash}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


class AuditHashChain:
    """Appends masked ``AuditEvent``s into a verifiable SHA-256 hash chain."""

    def __init__(self, *, checkpoint_key: bytes | None = None) -> None:
        self._checkpoint_key = checkpoint_key
        self._envelopes: list[AuditEnvelope] = []
        self._last_hash = GENESIS_HASH

    @property
    def envelopes(self) -> tuple[AuditEnvelope, ...]:
        return tuple(self._envelopes)

    def append(self, event: AuditEvent) -> AuditEnvelope:
        redacted = _redact_event(event)
        seq = len(self._envelopes)
        entry_hash = _compute_entry_hash(self._last_hash, redacted)
        ckpt_hmac = (
            _compute_checkpoint_hmac(self._checkpoint_key, seq, entry_hash)
            if self._checkpoint_key is not None
            else None
        )
        envelope = AuditEnvelope(
            sequence=seq,
            event=redacted,
            prev_hash=self._last_hash,
            entry_hash=entry_hash,
            checkpoint_hmac=ckpt_hmac,
            tamper_proof_claimed=self._checkpoint_key is not None,
        )
        self._envelopes.append(envelope)
        self._last_hash = entry_hash
        return envelope


def verify_audit_chain(
    envelopes: Sequence[AuditEnvelope],
    *,
    checkpoint_key: bytes | None = None,
) -> None:
    """Verify sequence continuity, prev_hash linkage, entry hashes, and optional HMAC."""
    expected_prev = GENESIS_HASH
    for expected_seq, env in enumerate(envelopes):
        if env.sequence != expected_seq:
            raise SecurityViolation(
                f"Denetim zinciri sıra bütünlüğü bozulmuş: beklenen {expected_seq}, bulunan {env.sequence}"
            )
        if env.prev_hash != expected_prev:
            raise SecurityViolation("Denetim zinciri prev_hash bağlantısı uyuşmuyor.")
        expected_hash = _compute_entry_hash(env.prev_hash, _redact_event(env.event))
        if env.entry_hash != expected_hash:
            raise SecurityViolation("Denetim zinciri kayıt özeti (entry_hash) doğrulanamadı.")
        if checkpoint_key is not None:
            expected_hmac = _compute_checkpoint_hmac(checkpoint_key, env.sequence, env.entry_hash)
            if env.checkpoint_hmac is None or not hmac.compare_digest(env.checkpoint_hmac, expected_hmac):
                raise SecurityViolation("Denetim zinciri HMAC kontrol noktası doğrulanamadı.")
        expected_prev = env.entry_hash


__all__ = ["GENESIS_HASH", "AuditEnvelope", "AuditHashChain", "verify_audit_chain"]
