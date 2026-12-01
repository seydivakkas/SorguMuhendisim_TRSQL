"""Tests for V2/F7.07 authenticated feedback review queue with PII masking & tenant isolation."""

from __future__ import annotations

import pytest

from backend.api import FeedbackReviewQueue
from backend.core import AuthContext, AuthorizationError, SecurityViolation


def _auth(tenant_id: str = "tenant-acme", user_id: str = "u-1") -> AuthContext:
    return AuthContext(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=frozenset({"analyst"}),
        allowed_tables=frozenset({"orders"}),
    )


def test_v2_t_f7_07_01_authorized_correction_record_created_and_masked() -> None:
    """V2-T-F7.07-01: Authorized feedback enters review queue with PII masked and no auto-training."""
    queue = FeedbackReviewQueue()
    auth = _auth()
    rec = queue.submit(
        auth=auth,
        request_id="req-42",
        request_owner_tenant_id="tenant-acme",
        request_owner_user_id="u-1",
        kind="correction",
        reason="Müşteri e-postası ali@example.com filtre dışında kaldı; KDV hariç olmalı.",
        corrected_sql_hint="SELECT SUM(net_amount) FROM orders",
    )
    assert rec.review_status == "queued"
    assert rec.auto_training_enabled is False
    assert rec.pii_masked is True
    assert "ali@example.com" not in rec.reason
    assert len(queue.list_for_tenant(auth)) == 1
    assert queue.list_for_tenant(_auth(tenant_id="tenant-other")) == ()


def test_v2_t_f7_07_02_secret_leak_or_cross_tenant_feedback_rejected() -> None:
    """V2-T-F7.07-02: Cross-tenant submission and credential/DSN leaks fail closed."""
    queue = FeedbackReviewQueue()
    auth = _auth("tenant-acme", "u-1")

    with pytest.raises(AuthorizationError):
        queue.submit(
            auth=auth,
            request_id="req-99",
            request_owner_tenant_id="tenant-beta",
            request_owner_user_id="u-2",
            kind="correction",
            reason="Yanlış sonuç",
        )

    with pytest.raises(SecurityViolation):
        queue.submit(
            auth=auth,
            request_id="req-43",
            request_owner_tenant_id="tenant-acme",
            request_owner_user_id="u-1",
            kind="correction",
            reason="Bağlantı: postgresql://user:pass@db:5432/erp",
        )
