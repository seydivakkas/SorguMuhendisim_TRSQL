"""Tests for V2/F4.09 governance approval workflow API."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import ApprovalWorkflowService, create_governance_router
from backend.auth import StaticAuthProvider
from backend.core import AuthContext
from backend.observability import InMemoryAuditSink


def _build_client() -> tuple[TestClient, InMemoryAuditSink]:
    sink = InMemoryAuditSink()
    service = ApprovalWorkflowService(audit_sink=sink)
    provider = StaticAuthProvider(
        {
            "author-token": AuthContext(
                user_id="steward-author",
                tenant_id="tenant-acme",
                roles=("steward",),
                allowed_tables=(),
            ),
            "approver-token": AuthContext(
                user_id="admin-approver",
                tenant_id="tenant-acme",
                roles=("admin",),
                allowed_tables=(),
            ),
            "viewer-token": AuthContext(
                user_id="viewer-1",
                tenant_id="tenant-acme",
                roles=("analyst",),
                allowed_tables=(),
            ),
            "analyst2-token": AuthContext(
                user_id="analyst-2",
                tenant_id="tenant-acme",
                roles=("analyst",),
                allowed_tables=(),
            ),
            "readonly-viewer-token": AuthContext(
                user_id="ro-viewer-1",
                tenant_id="tenant-acme",
                roles=("viewer",),
                allowed_tables=(),
            ),
            "other-tenant-steward-token": AuthContext(
                user_id="steward-beta",
                tenant_id="tenant-beta",
                roles=("steward",),
                allowed_tables=(),
            ),
        }
    )
    app = FastAPI()
    app.include_router(create_governance_router(service, provider))
    return TestClient(app), sink


def test_v2_t_f4_09_01_authorized_lifecycle_draft_review_approve_retire() -> None:
    """V2-T-F4.09-01: Authorized separate reviewer activates approved version and retires it."""
    client, sink = _build_client()

    created = client.post(
        "/v1/governance/approvals",
        headers={"Authorization": "Bearer author-token"},
        json={
            "record_id": "rec-net-margin",
            "artifact_kind": "metric",
            "artifact_id": "net_margin",
            "version": 1,
        },
    )
    assert created.status_code == 201
    assert created.json()["status"] == "draft"
    assert created.json()["revision"] == 1

    submitted = client.post(
        "/v1/governance/approvals/rec-net-margin/submit",
        headers={"Authorization": "Bearer author-token"},
        json={"expected_revision": 1},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "review"
    assert submitted.json()["revision"] == 2

    approved = client.post(
        "/v1/governance/approvals/rec-net-margin/approve",
        headers={"Authorization": "Bearer approver-token"},
        json={"expected_revision": 2},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["reviewer_id"] == "admin-approver"
    assert approved.json()["revision"] == 3

    retired = client.post(
        "/v1/governance/approvals/rec-net-margin/retire",
        headers={"Authorization": "Bearer approver-token"},
        json={"expected_revision": 3},
    )
    assert retired.status_code == 200
    assert retired.json()["status"] == "retired"
    assert len(sink.events) == 4


def test_v2_t_f4_09_02_blocks_self_approval_unauthorized_role_and_stale_revision() -> None:
    """V2-T-F4.09-02: Self-approval, non-approver role, and stale revision fail closed."""
    client, _ = _build_client()

    client.post(
        "/v1/governance/approvals",
        headers={"Authorization": "Bearer author-token"},
        json={
            "record_id": "rec-rule-1",
            "artifact_kind": "rule",
            "artifact_id": "fiscal_rule",
            "version": 1,
        },
    )
    client.post(
        "/v1/governance/approvals/rec-rule-1/submit",
        headers={"Authorization": "Bearer author-token"},
        json={"expected_revision": 1},
    )

    self_approve = client.post(
        "/v1/governance/approvals/rec-rule-1/approve",
        headers={"Authorization": "Bearer author-token"},
        json={"expected_revision": 2},
    )
    assert self_approve.status_code == 403

    viewer_approve = client.post(
        "/v1/governance/approvals/rec-rule-1/approve",
        headers={"Authorization": "Bearer viewer-token"},
        json={"expected_revision": 2},
    )
    assert viewer_approve.status_code == 403

    stale_approve = client.post(
        "/v1/governance/approvals/rec-rule-1/approve",
        headers={"Authorization": "Bearer approver-token"},
        json={"expected_revision": 1},
    )
    assert stale_approve.status_code == 409


def test_v2_t_f4_09_03_blocks_readonly_viewer_non_author_submit_and_cross_tenant_idor() -> None:
    """Read-only viewer cannot create drafts; non-author analyst cannot submit; cross-tenant gets 403."""
    client, _ = _build_client()

    # Read-only viewer blocked from creating draft -> 403
    ro_create = client.post(
        "/v1/governance/approvals",
        headers={"Authorization": "Bearer readonly-viewer-token"},
        json={
            "record_id": "rec-ro-1",
            "artifact_kind": "rule",
            "artifact_id": "r-ro",
            "version": 1,
        },
    )
    assert ro_create.status_code == 403

    # Analyst 1 creates a draft
    created = client.post(
        "/v1/governance/approvals",
        headers={"Authorization": "Bearer viewer-token"},
        json={
            "record_id": "rec-a1",
            "artifact_kind": "metric",
            "artifact_id": "m-a1",
            "version": 1,
        },
    )
    assert created.status_code == 201

    # Another non-approver user (analyst2) cannot submit analyst1's draft -> 403
    hijack_submit = client.post(
        "/v1/governance/approvals/rec-a1/submit",
        headers={"Authorization": "Bearer analyst2-token"},
        json={"expected_revision": 1},
    )
    assert hijack_submit.status_code == 403

    # Cross-tenant steward cannot submit or approve -> 403
    cross_submit = client.post(
        "/v1/governance/approvals/rec-a1/submit",
        headers={"Authorization": "Bearer other-tenant-steward-token"},
        json={"expected_revision": 1},
    )
    assert cross_submit.status_code == 403
    cross_approve = client.post(
        "/v1/governance/approvals/rec-a1/approve",
        headers={"Authorization": "Bearer other-tenant-steward-token"},
        json={"expected_revision": 1},
    )
    assert cross_approve.status_code == 403
