"""Governance, feedback, and connection-admin routers are mounted on the main app.

They share the app's authentication dependency, so failed-auth throttling
(PR #4) also protects them, and auth errors map to 401 instead of 500.
"""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.api import ApprovalWorkflowService, FeedbackReviewQueue, RateLimiter, create_app
from backend.auth import StaticAuthProvider
from backend.core.contracts import AuthContext

AUTHOR = {"Authorization": "Bearer tok-author"}
REVIEWER = {"Authorization": "Bearer tok-reviewer"}


def _users(analyst: AuthContext) -> dict[str, AuthContext]:
    author = analyst.model_copy(update={"user_id": "u-author", "roles": frozenset({"admin"})})
    reviewer = analyst.model_copy(update={"user_id": "u-reviewer", "roles": frozenset({"admin"})})
    return {"tok-author": author, "tok-reviewer": reviewer, "tok-analyst": analyst}


def _app(analyst: AuthContext, **kwargs: object) -> TestClient:
    app = create_app(
        pipeline=None,  # type: ignore[arg-type]
        auth_provider=StaticAuthProvider(_users(analyst)),
        **kwargs,  # type: ignore[arg-type]
    )
    return TestClient(app)


def test_routers_absent_unless_services_are_provided(analyst: AuthContext) -> None:
    client = _app(analyst)
    assert client.get("/v1/governance/approvals", headers=AUTHOR).status_code == 404
    assert client.get("/v1/feedback", headers=AUTHOR).status_code == 404


def test_governance_four_eyes_flow_through_main_app(analyst: AuthContext) -> None:
    client = _app(analyst, governance=ApprovalWorkflowService())
    assert client.get("/v1/governance/approvals").status_code == 401

    created = client.post(
        "/v1/governance/approvals",
        json={"record_id": "r-1", "artifact_kind": "metric", "artifact_id": "net_sales"},
        headers=AUTHOR,
    )
    assert created.status_code == 201, created.text
    rev = created.json()["revision"]
    submitted = client.post(
        "/v1/governance/approvals/r-1/submit", json={"expected_revision": rev}, headers=AUTHOR
    )
    assert submitted.status_code == 200, submitted.text
    rev = submitted.json()["revision"]

    # Author cannot approve their own draft; another admin can.
    self_approve = client.post(
        "/v1/governance/approvals/r-1/approve", json={"expected_revision": rev}, headers=AUTHOR
    )
    assert self_approve.status_code == 403
    approved = client.post(
        "/v1/governance/approvals/r-1/approve", json={"expected_revision": rev}, headers=REVIEWER
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    listed = client.get("/v1/governance/approvals", headers=REVIEWER)
    assert [r["record_id"] for r in listed.json()] == ["r-1"]


def test_feedback_router_authenticates_bearer_tokens(analyst: AuthContext) -> None:
    client = _app(analyst, feedback=FeedbackReviewQueue())
    body = {"request_id": "req-1", "reason": "Yanlış bayi listelendi."}
    assert client.post("/v1/feedback", json=body).status_code == 401
    assert (
        client.post("/v1/feedback", json=body, headers={"Authorization": "Bearer wrong"}).status_code == 401
    )
    ok = client.post("/v1/feedback", json=body, headers={"Authorization": "Bearer tok-analyst"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["tenant_id"] == analyst.tenant_id
    listed = client.get("/v1/feedback", headers={"Authorization": "Bearer tok-analyst"})
    assert len(listed.json()) == 1


def test_mounted_routers_share_failed_auth_throttling(analyst: AuthContext) -> None:
    client = _app(
        analyst,
        governance=ApprovalWorkflowService(),
        auth_failure_limiter=RateLimiter(limit_per_minute=2),
    )
    bad = {"Authorization": "Bearer guess"}
    codes = [client.get("/v1/governance/approvals", headers=bad).status_code for _ in range(3)]
    assert codes == [401, 401, 429]
