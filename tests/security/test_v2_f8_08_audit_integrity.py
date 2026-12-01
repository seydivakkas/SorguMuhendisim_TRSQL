"""Security tests for V2/F8.08 — Audit hash chain integrity and checkpoint verification."""

from __future__ import annotations

from uuid import uuid4

import pytest

from backend.core.contracts import AuditEvent
from backend.core.errors import SecurityViolation
from backend.observability import AuditHashChain, verify_audit_chain


def _event(stage: str, detail: str = "ok") -> AuditEvent:
    return AuditEvent(
        request_id=uuid4(),
        stage=stage,
        status="ok",
        user_id="u-1",
        tenant_id="t-demo",
        details={"msg": detail},
    )


@pytest.mark.security
def test_v2_f8_08_audit_chain_verifies_and_masks_before_hashing() -> None:
    """V2-T-F8.08-01: Valid hash chain passes verification and redacts PII before hashing."""
    chain = AuditHashChain(checkpoint_key=b"local-trusted-hmac-key")
    env0 = chain.append(_event("L1", "Bearer secret-token-123"))
    env1 = chain.append(_event("L6", "approved"))

    assert env0.tamper_proof_claimed is True
    assert "secret-token-123" not in env0.event.details["msg"]
    assert env1.prev_hash == env0.entry_hash
    verify_audit_chain(chain.envelopes, checkpoint_key=b"local-trusted-hmac-key")


@pytest.mark.security
def test_v2_f8_08_detects_deletion_reordering_and_honors_no_key_claim() -> None:
    """V2-T-F8.08-02: Deletion or reordering is detected; without key, tamper_proof_claimed is False."""
    keyless = AuditHashChain(checkpoint_key=None)
    e0 = keyless.append(_event("L1"))
    e1 = keyless.append(_event("L6"))
    e2 = keyless.append(_event("L7"))

    assert e0.tamper_proof_claimed is False
    assert e0.checkpoint_hmac is None
    verify_audit_chain(keyless.envelopes)

    # Deletion detected
    with pytest.raises(SecurityViolation, match="sıra bütünlüğü"):
        verify_audit_chain([e0, e2])

    # Reordering detected
    with pytest.raises(SecurityViolation, match="sıra bütünlüğü"):
        verify_audit_chain([e1, e0, e2])

    # Payload tampering detected
    tampered = e1.model_copy(update={"event": e1.event.model_copy(update={"status": "forged"})})
    with pytest.raises(SecurityViolation, match="entry_hash"):
        verify_audit_chain([e0, tampered, e2])
